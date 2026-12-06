"""传感器实体。"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_NAME, DEFAULT_NAME, DOMAIN, SENSOR_TYPES
from .coordinator import TaishangGasCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """创建传感器。"""
    coordinator: TaishangGasCoordinator = hass.data[DOMAIN][entry.entry_id]
    name = entry.data.get(CONF_NAME, DEFAULT_NAME)

    async_add_entities(
        TaishangGasSensor(coordinator, entry, key, meta, name)
        for key, meta in SENSOR_TYPES.items()
    )
    async_add_entities([TaishangGasRawSensor(coordinator, entry, name)])


class TaishangGasBase(CoordinatorEntity[TaishangGasCoordinator]):
    """公共部分。"""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TaishangGasCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": name,
            "manufacturer": "成都台商燃气",
            "model": "微网厅",
            "entry_type": DeviceEntryType.SERVICE,
        }


class TaishangGasSensor(TaishangGasBase, SensorEntity):
    """单个数据传感器。"""

    def __init__(
        self,
        coordinator: TaishangGasCoordinator,
        entry: ConfigEntry,
        key: str,
        meta: dict[str, Any],
        name: str,
    ) -> None:
        super().__init__(coordinator, entry, key, name)
        self._meta = meta
        self._attr_name = meta.get("name", key)
        self._attr_icon = meta.get("icon")
        self._attr_native_unit_of_measurement = meta.get("unit")

        if device_class := meta.get("device_class"):
            self._attr_device_class = SensorDeviceClass(device_class)
        if state_class := meta.get("state_class"):
            self._attr_state_class = SensorStateClass(state_class)

    @property
    def native_value(self) -> Any:
        value = self.coordinator.data.get(self._key) if self.coordinator.data else None
        if value is None or value == "":
            return None
        if self._meta.get("unit"):
            try:
                return float(str(value).replace(",", "").strip())
            except (TypeError, ValueError):
                return None
        return str(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.coordinator.data:
            return None
        keys = {
            "account_balance": ["_user_name", "_address", "_user_code", "_mobile"],
            "arrears": ["_user_name", "_address"],
            "last_mr_num": ["_raw"],
        }
        attrs: dict[str, Any] = {}
        for key in keys.get(self._key, []):
            value = self.coordinator.data.get(key)
            if value is not None:
                attrs[key.lstrip("_")] = value
        return attrs or None


class TaishangGasRawSensor(TaishangGasBase, SensorEntity):
    """接口原始响应，便于核对字段。"""

    def __init__(
        self,
        coordinator: TaishangGasCoordinator,
        entry: ConfigEntry,
        name: str,
    ) -> None:
        super().__init__(coordinator, entry, "raw", name)
        self._attr_name = "接口原始响应"
        self._attr_icon = "mdi:code-json"

    @property
    def native_value(self) -> str:
        return "正常" if self.coordinator.data else "无数据"

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self.coordinator.data:
            return None
        return {"raw": self.coordinator.data.get("_raw")}
