from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .codex_cli import fetch_status_from_codex
from .const import (
    CONF_CODEX_BIN,
    CONF_NPM_BIN,
    CONF_SCAN_INTERVAL,
    CONF_TIMEOUT,
    DEFAULT_CODEX_BIN,
    DEFAULT_NPM_BIN,
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DEFAULT_TIMEOUT_SECONDS,
    DOMAIN,
)
from .install import check_installation, install_codex_with_npm

_LOGGER = logging.getLogger(__name__)


class CodexStatusCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.config_entry = entry

        self.codex_bin = entry.options.get(
            CONF_CODEX_BIN,
            entry.data.get(CONF_CODEX_BIN, DEFAULT_CODEX_BIN),
        )
        self.npm_bin = entry.options.get(
            CONF_NPM_BIN,
            entry.data.get(CONF_NPM_BIN, DEFAULT_NPM_BIN),
        )
        self.timeout = int(
            entry.options.get(
                CONF_TIMEOUT,
                entry.data.get(CONF_TIMEOUT, DEFAULT_TIMEOUT_SECONDS),
            )
        )
        self.last_error: str | None = None
        self.installation: dict[str, Any] = {}
        self.install_result: dict[str, Any] = {}

        scan_interval_seconds = int(
            entry.options.get(
                CONF_SCAN_INTERVAL,
                entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_SECONDS),
            )
        )

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=scan_interval_seconds),
        )

    async def async_check_installation(self) -> None:
        self.installation = await self.hass.async_add_executor_job(
            check_installation,
            self.codex_bin,
            self.npm_bin,
            self.timeout,
        )

    async def async_install_codex(self) -> None:
        self.install_result = await self.hass.async_add_executor_job(
            install_codex_with_npm,
            self.npm_bin,
            180,
        )
        await self.async_check_installation()
        await self.async_request_refresh()

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            if not self.installation:
                await self.async_check_installation()

            data = await self.hass.async_add_executor_job(
                fetch_status_from_codex,
                self.codex_bin,
                self.timeout,
            )
        except Exception as err:
            self.last_error = str(err)
            raise UpdateFailed(self.last_error) from err

        self.last_error = None
        return data
