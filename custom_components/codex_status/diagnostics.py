from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: ConfigEntry,
) -> dict[str, Any]:
    coordinator = hass.data[DOMAIN].get(entry.entry_id)

    return {
        "entry": {
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "coordinator": {
            "last_update_success": getattr(coordinator, "last_update_success", None),
            "last_error": getattr(coordinator, "last_error", None),
            "installation": getattr(coordinator, "installation", {}),
            "install_result": getattr(coordinator, "install_result", {}),
            "data_keys": sorted((getattr(coordinator, "data", None) or {}).keys()),
        },
    }
