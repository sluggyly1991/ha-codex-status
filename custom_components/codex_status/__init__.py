from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .const import (
    DOMAIN,
    SERVICE_CHECK_INSTALLATION,
    SERVICE_INSTALL_CODEX,
    SERVICE_REFRESH,
)
from .coordinator import CodexStatusCoordinator
from .install import check_installation, install_codex_with_npm

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BUTTON]
CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    async def _handle_refresh(call: ServiceCall) -> None:
        entries: dict[str, CodexStatusCoordinator] = hass.data.get(DOMAIN, {})
        if not entries:
            raise HomeAssistantError("No Codex Status entries are loaded")

        for coordinator in entries.values():
            await coordinator.async_request_refresh()

    async def _handle_check_installation(call: ServiceCall) -> None:
        entries: dict[str, CodexStatusCoordinator] = hass.data.get(DOMAIN, {})
        if not entries:
            raise HomeAssistantError("No Codex Status entries are loaded")

        for coordinator in entries.values():
            await coordinator.async_check_installation()

    async def _handle_install_codex(call: ServiceCall) -> None:
        entries: dict[str, CodexStatusCoordinator] = hass.data.get(DOMAIN, {})
        if not entries:
            raise HomeAssistantError("No Codex Status entries are loaded")

        for coordinator in entries.values():
            await coordinator.async_install_codex()

    hass.services.async_register(DOMAIN, SERVICE_REFRESH, _handle_refresh)
    hass.services.async_register(DOMAIN, SERVICE_CHECK_INSTALLATION, _handle_check_installation)
    hass.services.async_register(DOMAIN, SERVICE_INSTALL_CODEX, _handle_install_codex)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})

    coordinator = CodexStatusCoordinator(hass, entry)
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await coordinator.async_check_installation()
    await coordinator.async_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)

    return unloaded
