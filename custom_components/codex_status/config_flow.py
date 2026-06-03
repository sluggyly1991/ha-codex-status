from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback

from .const import (
    CONF_CODEX_BIN,
    CONF_ENABLE_INSTALL_BUTTON,
    CONF_NAME,
    CONF_NPM_BIN,
    CONF_SCAN_INTERVAL,
    CONF_TIMEOUT,
    DEFAULT_CODEX_BIN,
    DEFAULT_ENABLE_INSTALL_BUTTON,
    DEFAULT_NAME,
    DEFAULT_NPM_BIN,
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DEFAULT_TIMEOUT_SECONDS,
    DOMAIN,
)


class CodexStatusConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            await self.async_set_unique_id("codex_status")
            self._abort_if_unique_id_configured()

            return self.async_create_entry(
                title=user_input[CONF_NAME],
                data=user_input,
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): str,
                vol.Required(CONF_CODEX_BIN, default=DEFAULT_CODEX_BIN): str,
                vol.Required(CONF_NPM_BIN, default=DEFAULT_NPM_BIN): str,
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=DEFAULT_SCAN_INTERVAL_SECONDS,
                ): vol.All(vol.Coerce(int), vol.Range(min=60, max=86400)),
                vol.Required(
                    CONF_TIMEOUT,
                    default=DEFAULT_TIMEOUT_SECONDS,
                ): vol.All(vol.Coerce(int), vol.Range(min=10, max=120)),
                vol.Required(
                    CONF_ENABLE_INSTALL_BUTTON,
                    default=DEFAULT_ENABLE_INSTALL_BUTTON,
                ): bool,
            }
        )

        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return CodexStatusOptionsFlow(config_entry)


class CodexStatusOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, config_entry) -> None:
        self.config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_CODEX_BIN,
                    default=self.config_entry.options.get(
                        CONF_CODEX_BIN,
                        self.config_entry.data.get(CONF_CODEX_BIN, DEFAULT_CODEX_BIN),
                    ),
                ): str,
                vol.Required(
                    CONF_NPM_BIN,
                    default=self.config_entry.options.get(
                        CONF_NPM_BIN,
                        self.config_entry.data.get(CONF_NPM_BIN, DEFAULT_NPM_BIN),
                    ),
                ): str,
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=self.config_entry.options.get(
                        CONF_SCAN_INTERVAL,
                        self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_SECONDS),
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=60, max=86400)),
                vol.Required(
                    CONF_TIMEOUT,
                    default=self.config_entry.options.get(
                        CONF_TIMEOUT,
                        self.config_entry.data.get(CONF_TIMEOUT, DEFAULT_TIMEOUT_SECONDS),
                    ),
                ): vol.All(vol.Coerce(int), vol.Range(min=10, max=120)),
                vol.Required(
                    CONF_ENABLE_INSTALL_BUTTON,
                    default=self.config_entry.options.get(
                        CONF_ENABLE_INSTALL_BUTTON,
                        self.config_entry.data.get(CONF_ENABLE_INSTALL_BUTTON, DEFAULT_ENABLE_INSTALL_BUTTON),
                    ),
                ): bool,
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema)
