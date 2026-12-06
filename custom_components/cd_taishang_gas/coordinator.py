"""数据协调器。"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ApiError, AuthFailed, TaishangGasApi
from .const import (
    CONF_CONS_NO,
    CONF_DOMAIN_ID,
    CONF_MOBILE,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    DEFAULT_CONS_NO,
    DEFAULT_DOMAIN_ID,
    DEFAULT_MOBILE,
    DEFAULT_PASSWORD,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class TaishangGasCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """定时拉取燃气账户数据。"""

    def __init__(self, hass: HomeAssistant, config: dict[str, Any]) -> None:
        cons_no = str(config.get(CONF_CONS_NO, DEFAULT_CONS_NO))
        self._token_store = Store(hass, 1, f"{DOMAIN}.token.{cons_no}")
        self.api = TaishangGasApi(
            async_get_clientsession(hass),
            config.get(CONF_MOBILE, DEFAULT_MOBILE),
            config.get(CONF_PASSWORD, DEFAULT_PASSWORD),
            cons_no,
            config.get(CONF_DOMAIN_ID, DEFAULT_DOMAIN_ID),
            token_saver=self._async_save_token,
        )
        hours = int(config.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=hours),
        )

    async def async_load_token(self) -> None:
        """恢复上次保存的 token，避免重启后重复登录触发风控。"""
        saved = await self._token_store.async_load()
        if isinstance(saved, dict):
            self.api.set_token(saved.get("token", ""), saved.get("expiry", 0))

    async def _async_save_token(self, token: str, expiry: float) -> None:
        await self._token_store.async_save({"token": token, "expiry": expiry})

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.api.async_fetch()
        except (ApiError, AuthFailed) as err:
            raise UpdateFailed(str(err)) from err
