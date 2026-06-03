# Codex Status for Home Assistant

![Codex Status overview](docs/images/codex-status-overview.svg)

<a href="https://www.buymeacoffee.com/sluggyly1991" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/default-orange.png" alt="Buy Me A Coffee" height="41" width="174"></a>


Codex Status is a Home Assistant custom integration that exposes local OpenAI Codex CLI account usage as Home Assistant entities.

The integration reads Codex account rate limits through the local Codex app-server API:

```bash
codex app-server --listen stdio://
```

It does not scrape the Codex terminal UI as its primary data source. The TUI `/status` parser is only kept as a fallback.

## Features

### Usage sensors

- `5h verbleibend`
- `5h genutzt`
- `5h Reset`
- `Weekly verbleibend`
- `Weekly genutzt`
- `Weekly Reset`
- `Account`
- `Plan`
- `Version`

### Diagnostic sensors

- `Codex Pfad`
- `Installierte Codex Version`
- `Login Status`
- `npm Pfad`

### Buttons and services

- `Aktualisieren`
- `Installation pruefen`
- Optional: `Codex installieren`

Services:

```yaml
codex_status.refresh
codex_status.check_installation
codex_status.install_codex
```

## Requirements

- Home Assistant with custom integrations enabled
- HACS, if installing through the Home Assistant Community Store
- OpenAI Codex CLI installed in the Home Assistant environment
- Codex CLI logged in with ChatGPT auth

An OpenAI Platform API key is not enough for the 5h and weekly ChatGPT/Codex plan limits. These limits belong to the ChatGPT-authenticated Codex account and are exposed locally by Codex through the app-server API.

## Installation with HACS

1. Open HACS in Home Assistant.
2. Open the three-dot menu and select **Custom repositories**.
3. Add this repository URL.
4. Select **Integration** as the category.
5. Install **Codex Status**.
6. Restart Home Assistant.
7. Add **Codex Status** from **Settings > Devices & services > Add integration**.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=sluggyly1991&repository=ha-codex-status)

## Manual installation

Copy this folder:

```text
custom_components/codex_status
```

to your Home Assistant configuration:

```text
/config/custom_components/codex_status
```

Then restart Home Assistant and add the integration from the UI.

## Install Codex CLI

Codex must be installed where Home Assistant can execute it.

For Home Assistant Core or any normal Python/host installation, install Codex on the same system that runs Home Assistant:

```bash
npm install -g @openai/codex
```

Then verify:

```bash
which codex
codex --version
```

Expected example:

```text
/usr/local/bin/codex
codex-cli 0.136.0
```

## Codex login

Log in before adding the integration:

```bash
codex login
```

If the environment has no browser callback, use device auth:

```bash
codex login --device-auth
```

Codex prints a URL and code. Open the URL in your browser and complete the login.

Verify the login:

```bash
codex login status
```

Expected example:

```text
Logged in using ChatGPT
```

Alternative with an access token:

```bash
printenv CODEX_ACCESS_TOKEN | codex login --with-access-token
```

Do not store tokens in dashboards or plain Home Assistant YAML files.

## Docker setup

Only follow this section if Home Assistant runs in Docker.

![Docker setup](docs/images/docker-setup.svg)

If Home Assistant runs in Docker, Codex CLI must be installed inside the same container. Installing Codex only on the host system is not enough.

Create a `Dockerfile` next to your `docker-compose.yml`:

```dockerfile
FROM ghcr.io/home-assistant/home-assistant:stable

RUN apk add --no-cache nodejs npm
RUN npm install -g @openai/codex
```

Change your Home Assistant service from an image reference to a local build:

```yaml
services:
  homeassistant:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: homeassistant
    restart: unless-stopped
    network_mode: host
    privileged: true
    volumes:
      - /mnt/homeassistant/config:/config
      - /mnt/homeassistant/codex:/root/.codex
      - /etc/localtime:/etc/localtime:ro
    environment:
      TZ: Europe/Berlin
```

The important part is the persistent Codex auth volume:

```yaml
- /mnt/homeassistant/codex:/root/.codex
```

Without this volume, the Codex login can be lost when the container is rebuilt.

Rebuild and restart:

```bash
docker compose build homeassistant
docker compose up -d homeassistant
```

Then log in inside the container:

```bash
docker exec -it homeassistant sh
codex login --device-auth
codex login status
```

## Verify inside Home Assistant environment

Run these commands in the same environment Home Assistant runs in.

For Docker:

```bash
docker exec -it homeassistant sh
```

For non-Docker installations, use the regular shell/user that runs Home Assistant.

Then check:

```bash
which codex
codex --version
codex login status
codex doctor --json
```

## Integration configuration

The config flow asks for:

- **Name**: device name, default `Codex`
- **Codex binary**: command or full path, default `codex`
- **npm binary**: command or full path, default `npm`
- **Polling interval**: default `300` seconds
- **Timeout**: default `25` seconds
- **Install button**: optional button that runs `npm install -g @openai/codex`

Recommended paths in containers:

```text
Codex binary: /usr/local/bin/codex
npm binary: /usr/bin/npm
```

If `codex` is already in `PATH`, the default value is enough.

## Startup checklist

Before adding the integration, verify these commands inside the Home Assistant environment:

```bash
which codex
codex --version
codex login status
codex doctor --json
```

The integration itself uses:

```bash
codex app-server --listen stdio://
```

If Codex is installed and logged in, the sensors should receive values after the first refresh.

## Troubleshooting

### Codex not found

Check inside the container:

```bash
which codex
```

If no path is returned, install Codex in the Home Assistant environment or rebuild the Docker image.

### Login status is not OK

Run:

```bash
codex login status
```

If no ChatGPT login is available, run:

```bash
codex login --device-auth
```

### No usage values

Run:

```bash
codex doctor --json
```

Common causes:

- Codex is installed on the host, but not in the Home Assistant container.
- `/root/.codex` is not persisted.
- The configured Codex path is wrong.
- The timeout is too low for the host.
- Network or DNS blocks Codex from reaching ChatGPT.

Increase the integration timeout to `60` seconds if the app-server starts slowly.

### Bubblewrap warning

On some containers Codex logs:

```text
Codex could not find bubblewrap on PATH
```

Codex can still continue with its bundled bubblewrap. If the app-server returns rate limits, this warning can be ignored.

## Security notes

The integration does not store Codex credentials. Codex stores its own auth state in `CODEX_HOME`, usually:

```text
/root/.codex
```

Recommended:

- Use device auth.
- Persist `.codex` as a Docker volume.
- Keep tokens out of dashboards and YAML files.
- Do not expose the Home Assistant container shell to untrusted users.

## HACS publishing notes

For HACS, this repository must be public on GitHub and contain exactly one integration under `custom_components/`.

Recommended GitHub repository settings:

- Description: `Home Assistant integration for OpenAI Codex CLI usage and rate limits`
- Topics: `home-assistant`, `hacs`, `custom-component`, `codex`, `openai`
- Releases: publish GitHub releases for versioned HACS installs
