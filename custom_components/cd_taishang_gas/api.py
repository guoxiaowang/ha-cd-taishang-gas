"""成都台商燃气微网厅接口客户端。

复现 H5 前端的登录与查询请求：手机号/密码用 AES-ECB 加密后传给
/login/doLoginByPwd，再用拿到的 token 查询余额、欠费与最近抄表数据。
"""

from __future__ import annotations

import base64
import json
import logging
import time
from typing import Any

import aiohttp
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .const import AES_KEY, API_BASE, AUTH_FAIL_CODES, DEFAULT_TIMEOUT

_LOGGER = logging.getLogger(__name__)


class ApiError(Exception):
    """接口请求失败。"""


class AuthFailed(Exception):
    """账号或密码错误 / 登录态失效。"""


def _pkcs7_pad(raw: bytes) -> bytes:
    pad = 16 - len(raw) % 16
    return raw + bytes([pad]) * pad


def aes_encrypt(text: str) -> str:
    """与前端 CryptoJS.AES.encrypt(..., ECB, Pkcs7) 保持一致。"""
    encryptor = Cipher(algorithms.AES(AES_KEY), modes.ECB()).encryptor()
    encrypted = encryptor.update(_pkcs7_pad(text.encode("utf-8"))) + encryptor.finalize()
    return base64.b64encode(encrypted).decode("ascii")


def _token_expiry(token: str) -> float:
    """从 JWT payload 里读取 exp（本接口是毫秒时间戳）。"""
    try:
        part = token.split(".")[1]
        part += "=" * (-len(part) % 4)
        payload = json.loads(base64.urlsafe_b64decode(part))
        exp = float(payload.get("exp", 0))
        return exp / 1000 if exp > 1e11 else exp
    except Exception:  # noqa: BLE001
        return 0.0


class TaishangGasApi:
    """token 自动续期的燃气接口客户端。"""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        mobile: str,
        password: str,
        cons_no: str,
        domain_id: int,
        token_saver: Any = None,
    ) -> None:
        self._session = session
        self._mobile = str(mobile).strip()
        self._password = str(password)
        self._cons_no = str(cons_no).strip()
        self._domain_id = str(domain_id)
        self._token = ""
        self._expiry = 0.0
        self._token_saver = token_saver

    def set_token(self, token: str, expiry: float) -> None:
        """恢复已保存的 token，避免重启后重复登录。"""
        self._token = token or ""
        self._expiry = float(expiry or 0)

    def _headers(self) -> dict[str, str]:
        return {
            "token": self._token,
            "part": "WECHAT",
            "domainId": self._domain_id,
            "openId": "",
            "Accept": "*/*",
            "Content-Type": "application/json; charset=utf-8",
        }

    async def _request(
        self, method: str, path: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        url = f"{API_BASE}{path}"
        try:
            async with self._session.request(
                method,
                url,
                params=params,
                headers=self._headers(),
                json={} if method.upper() == "POST" else None,
                timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT),
            ) as resp:
                raw = await resp.text()
        except aiohttp.ClientError as err:
            raise ApiError(f"网络请求失败：{err}") from err

        if resp.status >= 400:
            raise ApiError(f"接口返回 HTTP {resp.status}：{raw[:160]}")

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as err:
            raise ApiError(f"接口返回的不是 JSON：{raw[:160]}") from err

        if not isinstance(data, dict):
            raise ApiError("接口返回格式异常")

        if str(data.get("code")) in AUTH_FAIL_CODES and path != "/login/doLoginByPwd":
            _LOGGER.debug("登录态失效（%s），重新登录", data.get("code"))
            self._token = ""
            raise AuthFailed(str(data.get("msg", "登录态失效")))

        return data

    async def async_login(self) -> None:
        """用手机号+密码换取 token。"""
        params = {
            "mobile": aes_encrypt(self._mobile),
            "password": aes_encrypt(self._password),
        }
        try:
            async with self._session.post(
                f"{API_BASE}/login/doLoginByPwd",
                params=params,
                headers=self._headers(),
                json={},
                timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT),
            ) as resp:
                raw = await resp.text()
        except aiohttp.ClientError as err:
            raise ApiError(f"登录请求失败：{err}") from err

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as err:
            raise ApiError(f"登录返回格式异常：{raw[:160]}") from err

        if not data.get("success") or not isinstance(data.get("obj"), dict):
            msg = str(data.get("msg", "未知错误"))
            if "异常" in msg:
                msg += "（可能是登录过于频繁被风控，请稍后再试或在微信里确认账号状态）"
            raise AuthFailed(f"登录失败：{msg}")

        token = data["obj"].get("token")
        if not token:
            raise AuthFailed("登录响应中没有 token")

        self._token = token
        self._expiry = _token_expiry(token)
        if self._token_saver is not None:
            await self._token_saver(token, self._expiry)
        _LOGGER.debug("登录成功，token 有效期至 %s", self._expiry)

    async def async_ensure_login(self) -> None:
        """token 缺失或剩余不足 2 分钟时重新登录。"""
        if not self._token or self._expiry - time.time() < 120:
            await self.async_login()

    async def async_verify(self) -> None:
        """配置阶段校验账号可用性。"""
        await self.async_login()
        data = await self._request("GET", "/gascard/findCode", {"code": self._cons_no})
        if not data.get("success") or not isinstance(data.get("obj"), dict):
            raise ApiError(f"户号校验失败：{data.get('msg', '未知错误')}")

    async def async_fetch(self) -> dict[str, Any]:
        """拉取全部传感器数据。"""
        await self.async_ensure_login()

        # 登录态可能刚过期（服务端判定和本地 exp 有偏差），失败时重试一次
        for attempt in (0, 1):
            try:
                return await self._fetch_all()
            except AuthFailed:
                if attempt:
                    raise
                await self.async_login()

        raise AuthFailed("登录态失效")

    async def _fetch_all(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        raw: dict[str, Any] = {}

        card = await self._request(
            "GET", "/gascard/findCode", {"code": self._cons_no}
        )
        raw["card"] = card.get("obj")
        if isinstance(card.get("obj"), dict):
            info = card["obj"]
            result["account_balance"] = info.get("presBalance")
            result["last_balance"] = info.get("lastBalance")
            result["_user_name"] = info.get("userName")
            result["_address"] = info.get("gasAddress")
            result["_user_code"] = info.get("userCode")
            result["_mobile"] = info.get("mobile")

        topic = await self._request(
            "GET", "/topInfoShow/findUserTopicInfo", {"userCode": self._cons_no}
        )
        raw["topic"] = topic.get("obj")
        if isinstance(topic.get("obj"), dict):
            result["arrears"] = topic["obj"].get("oweMoney")

        meter = await self._request(
            "POST", "/readMeter/lastNum", {"payCode": self._cons_no}
        )
        raw["meter"] = meter.get("obj")
        if isinstance(meter.get("obj"), dict):
            last = meter["obj"]
            result["last_mr_num"] = last.get("lastMrNum")
            result["last_amount"] = last.get("lastAmount")
            result["last_mr_date"] = last.get("lastMrDate")
            result["bill_month"] = last.get("ym")
            result["meter_code"] = last.get("gmCode")

        # 余额以账户接口为准，主题板里的 presBalance 只作兜底
        if result.get("account_balance") is None and isinstance(topic.get("obj"), dict):
            result["account_balance"] = topic["obj"].get("presBalance")

        result["_raw"] = raw
        return result
