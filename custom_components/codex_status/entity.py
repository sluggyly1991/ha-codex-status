from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class CodexStatusEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entity_key: str) -> None:
        super().__init__(coordinator)
        self.entity_key = entity_key
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{entity_key}"

    @property
    def device_info(self) -> DeviceInfo:
        name = self.coordinator.config_entry.data.get("name", "Codex")
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.config_entry.entry_id)},
            name=name,
            manufacturer="OpenAI",
            model="Codex CLI app-server",
            sw_version="0.6.0",
        )

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        installation = self.coordinator.installation or {}
        return {
            "last_update_success": self.coordinator.last_update_success,
            "last_error": self.coordinator.last_error,
            "codex_found": installation.get("codex_found"),
            "codex_path": installation.get("codex_path"),
            "npm_found": installation.get("npm_found"),
            "npm_path": installation.get("npm_path"),
            "login_ok": installation.get("login_ok"),
            "raw_keys": sorted(data.keys()),
        }
