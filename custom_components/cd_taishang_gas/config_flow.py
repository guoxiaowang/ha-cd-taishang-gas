"""配置流程：填写账号户号并校验。"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import ApiError, AuthFailed, TaishangGasApi
from .const import (
    CONF_CONS_NO,
    CONF_DOMAIN_ID,
    CONF_MOBILE,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    DEFAULT_CONS_NO,
    DEFAULT_DOMAIN_ID,
    DEFAULT_MOBILE,
    DEFAULT_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
            vol.Required(
                CONF_MOBILE, default=defaults.get(CONF_MOBILE, DEFAULT_MOBILE)
            ): str,
            vol.Required(
                CONF_PASSWORD, default=defaults.get(CONF_PASSWORD, "")
            ): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
            vol.Required(
                CONF_CONS_NO, default=defaults.get(CONF_CONS_NO, DEFAULT_CONS_NO)
            ): str,
            vol.Required(
                CONF_DOMAIN_ID, default=defaults.get(CONF_DOMAIN_ID, DEFAULT_DOMAIN_ID)
            ): vol.All(vol.Coerce(int), vol.Range(min=1)),
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
        }
    )


class TaishangGasConfigFlow(ConfigFlow, domain=DOMAIN):
    """首次配置。"""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            api = TaishangGasApi(
                async_get_clientsession(self.hass),
                user_input[CONF_MOBILE],
                user_input[CONF_PASSWORD],
                user_input[CONF_CONS_NO],
                user_input[CONF_DOMAIN_ID],
            )
            try:
                await api.async_verify()
            except AuthFailed:
                errors["base"] = "invalid_auth"
            except ApiError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(str(user_input[CONF_CONS_NO]))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_NAME], data=user_input
                )

        return self.async_show_form(
            step_id="user", data_schema=_schema({}), errors=errors
        )

    async def async_step_import(
        self, user_input: dict[str, Any]
    ) -> ConfigFlowResult:
        """从 configuration.yaml 导入配置。"""
        return await self.async_step_user(user_input)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return TaishangGasOptionsFlow()


class TaishangGasOptionsFlow(OptionsFlow):
    """修改账号、户号与更新间隔。"""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            api = TaishangGasApi(
                async_get_clientsession(self.hass),
                user_input[CONF_MOBILE],
                user_input[CONF_PASSWORD],
                user_input[CONF_CONS_NO],
                user_input[CONF_DOMAIN_ID],
            )
            try:
                await api.async_verify()
            except AuthFailed:
                errors["base"] = "invalid_auth"
            except ApiError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init", data_schema=_schema(current), errors=errors
        )
