from __future__ import annotations

DOMAIN = "codex_status"

CONF_NAME = "name"
CONF_CODEX_BIN = "codex_bin"
CONF_NPM_BIN = "npm_bin"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_TIMEOUT = "timeout"
CONF_ENABLE_INSTALL_BUTTON = "enable_install_button"

DEFAULT_NAME = "Codex"
DEFAULT_CODEX_BIN = "codex"
DEFAULT_NPM_BIN = "npm"
DEFAULT_SCAN_INTERVAL_SECONDS = 300
DEFAULT_TIMEOUT_SECONDS = 25
DEFAULT_ENABLE_INSTALL_BUTTON = False

SERVICE_REFRESH = "refresh"
SERVICE_CHECK_INSTALLATION = "check_installation"
SERVICE_INSTALL_CODEX = "install_codex"
