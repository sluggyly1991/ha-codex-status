from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ENABLE_INSTALL_BUTTON, DOMAIN
from .entity import CodexStatusEntity


REFRESH = ButtonEntityDescription(key="refresh", translation_key="refresh")
CHECK_INSTALLATION = ButtonEntityDescription(key="check_installation", translation_key="check_installation")
INSTALL_CODEX = ButtonEntityDescription(key="install_codex", translation_key="install_codex")

BUTTON_NAMES = {
    "refresh": "Aktualisieren",
    "check_installation": "Installation prüfen",
    "install_codex": "Codex installieren",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]

    buttons = [
        CodexRefreshButton(coordinator, REFRESH),
        CodexCheckInstallationButton(coordinator, CHECK_INSTALLATION),
    ]

    install_enabled = entry.options.get(
        CONF_ENABLE_INSTALL_BUTTON,
        entry.data.get(CONF_ENABLE_INSTALL_BUTTON, False),
    )

    if install_enabled:
        buttons.append(CodexInstallButton(coordinator, INSTALL_CODEX))

    async_add_entities(buttons)


class CodexRefreshButton(CodexStatusEntity, ButtonEntity):
    entity_description: ButtonEntityDescription

    def __init__(self, coordinator, description: ButtonEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._attr_name = BUTTON_NAMES.get(description.key, description.key)

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()


class CodexCheckInstallationButton(CodexStatusEntity, ButtonEntity):
    entity_description: ButtonEntityDescription

    def __init__(self, coordinator, description: ButtonEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._attr_name = BUTTON_NAMES.get(description.key, description.key)

    async def async_press(self) -> None:
        await self.coordinator.async_check_installation()
        self.coordinator.async_update_listeners()


class CodexInstallButton(CodexStatusEntity, ButtonEntity):
    entity_description: ButtonEntityDescription

    def __init__(self, coordinator, description: ButtonEntityDescription) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description
        self._attr_name = BUTTON_NAMES.get(description.key, description.key)

    async def async_press(self) -> None:
        await self.coordinator.async_install_codex()
