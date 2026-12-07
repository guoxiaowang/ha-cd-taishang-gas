"""常量定义。"""

from __future__ import annotations

from datetime import timedelta

DOMAIN = "cd_taishang_gas"

CONF_NAME = "name"
CONF_MOBILE = "mobile"
CONF_PASSWORD = "password"
CONF_CONS_NO = "cons_no"
CONF_DOMAIN_ID = "domain_id"
CONF_SCAN_INTERVAL = "scan_interval"

DEFAULT_NAME = "台商燃气"
# 账号信息不在代码中预置，统一由 HA 界面填写并保存在配置条目里
DEFAULT_MOBILE = ""
DEFAULT_PASSWORD = ""
DEFAULT_CONS_NO = ""
DEFAULT_DOMAIN_ID = 2124
DEFAULT_SCAN_INTERVAL = 24  # 小时：token 约 30 分钟过期，每次刷新都要登录，24h 一次可降低风控概率

API_BASE = "http://wx.xycdts.qjcode.com/app_api"
AES_KEY = b"Qj03@22&X*y#!1wT"
DEFAULT_TIMEOUT = 20

# 这些码表示登录态失效，需要重新登录
AUTH_FAIL_CODES = {"110", "120", "006", "307", "600"}

SENSOR_TYPES: dict[str, dict] = {
    "account_balance": {
        "name": "账户余额",
        "unit": "¥",
        "device_class": "monetary",
        "state_class": "measurement",
        "icon": "mdi:wallet-outline",
    },
    "arrears": {
        "name": "欠费金额",
        "unit": "¥",
        "device_class": "monetary",
        "state_class": "measurement",
        "icon": "mdi:alert-circle-outline",
    },
    "last_balance": {
        "name": "上期余额",
        "unit": "¥",
        "device_class": "monetary",
        "state_class": "measurement",
        "icon": "mdi:cash-clock",
    },
    "last_mr_num": {
        "name": "上次抄表底数",
        "unit": "m³",
        "device_class": "gas",
        "state_class": "total_increasing",
        "icon": "mdi:gauge",
    },
    "last_amount": {
        "name": "上次用气量",
        "unit": "m³",
        "state_class": "measurement",
        "icon": "mdi:fire",
    },
    "last_mr_date": {
        "name": "上次抄表日期",
        "icon": "mdi:calendar-clock",
    },
    "bill_month": {
        "name": "账单月份",
        "icon": "mdi:calendar-range",
    },
    "meter_code": {
        "name": "表具编号",
        "icon": "mdi:identifier",
    },
}

SCAN_INTERVAL = timedelta(hours=DEFAULT_SCAN_INTERVAL)
