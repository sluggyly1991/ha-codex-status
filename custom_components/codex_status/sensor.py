from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import CodexStatusEntity


def _float_value(data: dict[str, Any], key: str):
    value = data.get(key)
    if value is None or value == "":
        return None
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def _text_value(data: dict[str, Any], key: str):
    value = data.get(key)
    if value is None:
        return None
    return str(value)


def _timestamp_value(data: dict[str, Any], key: str):
    value = data.get(key)
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _install_text(coordinator, key: str):
    installation = coordinator.installation or {}
    value = installation.get(key)
    if value is None:
        return None
    return str(value)


@dataclass(frozen=True, kw_only=True)
class CodexSensorEntityDescription(SensorEntityDescription):
    value_fn: Callable[[dict[str, Any], str], Any]


SENSORS: tuple[CodexSensorEntityDescription, ...] = (
    CodexSensorEntityDescription(
        key="five_hour_remaining_percent",
        translation_key="five_hour_remaining_percent",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_float_value,
    ),
    CodexSensorEntityDescription(
        key="five_hour_used_percent",
        translation_key="five_hour_used_percent",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_float_value,
    ),
    CodexSensorEntityDescription(
        key="weekly_remaining_percent",
        translation_key="weekly_remaining_percent",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_float_value,
    ),
    CodexSensorEntityDescription(
        key="weekly_used_percent",
        translation_key="weekly_used_percent",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=_float_value,
    ),
    CodexSensorEntityDescription(
        key="five_hour_reset",
        translation_key="five_hour_reset",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_timestamp_value,
    ),
    CodexSensorEntityDescription(
        key="weekly_reset",
        translation_key="weekly_reset",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_timestamp_value,
    ),
    CodexSensorEntityDescription(key="account", translation_key="account", value_fn=_text_value),
    CodexSensorEntityDescription(key="plan", translation_key="plan", value_fn=_text_value),
    CodexSensorEntityDescription(key="model", translation_key="model", value_fn=_text_value),
    CodexSensorEntityDescription(key="version", translation_key="version", value_fn=_text_value),
)


INSTALL_SENSORS = {
    "codex_path": "codex_path",
    "codex_version": "codex_version",
    "login_status": "login_status",
    "npm_path": "npm_path",
}

SENSOR_NAMES = {
    "five_hour_remaining_percent": "5h verbleibend",
    "five_hour_used_percent": "5h genutzt",
    "weekly_remaining_percent": "Weekly verbleibend",
    "weekly_used_percent": "Weekly genutzt",
    "five_hour_reset": "5h Reset",
    "weekly_reset": "Weekly Reset",
    "account": "Account",
    "plan": "Plan",
    "model": "Model",
    "version": "Version",
    "codex_path": "Codex Pfad",
    "codex_version": "Installierte Codex Version",
    "login_status": "Login Status",
    "npm_path": "npm Pfad",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [CodexStatusSensor(coordinator, description) for description in SENSORS]
    entities.extend(CodexInstallSensor(coordinator, key, translation_key) for key, translation_key in INSTALL_SENSORS.items())
    async_add_entities(entities)


class CodexStatusSensor(CodexStatusEntity, SensorEntity):
    entity_description: CodexSensorEntityDescription

    def __init__(self, coordinator, description: CodexSensorEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._attr_name = SENSOR_NAMES.get(description.key, description.key)

    @property
    def available(self) -> bool:
        data = self.coordinator.data or {}
        return super().available and self.entity_description.key in data

    @property
    def native_value(self):
        data = self.coordinator.data or {}
        return self.entity_description.value_fn(data, self.entity_description.key)


class CodexInstallSensor(CodexStatusEntity, SensorEntity):
    def __init__(self, coordinator, key: str, translation_key: str) -> None:
        super().__init__(coordinator, key)
        self._attr_translation_key = translation_key
        self._attr_name = SENSOR_NAMES.get(key, key)
        self.key = key

    @property
    def native_value(self):
        installation = self.coordinator.installation or {}
        value = installation.get(self.key)
        if value is None:
            return None
        return str(value)
