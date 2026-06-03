from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any


COMMON_CODEX_PATHS = [
    "/usr/local/bin/codex",
    "/usr/bin/codex",
    "/opt/homebrew/bin/codex",
    "/homeassistant/.npm-global/bin/codex",
    "/config/.npm-global/bin/codex",
]


class CodexInstallError(RuntimeError):
    pass


def resolve_binary(binary: str, extra_paths: list[str] | None = None) -> str | None:
    if os.path.sep in binary:
        return binary if os.path.exists(binary) else None

    resolved = shutil.which(binary)
    if resolved:
        return resolved

    for candidate in extra_paths or []:
        if os.path.exists(candidate):
            return candidate

    return None


def check_installation(codex_bin: str = "codex", npm_bin: str = "npm", timeout: int = 20) -> dict[str, Any]:
    codex_path = resolve_binary(codex_bin, COMMON_CODEX_PATHS)
    npm_path = resolve_binary(npm_bin)

    result: dict[str, Any] = {
        "codex_found": bool(codex_path),
        "codex_path": codex_path,
        "npm_found": bool(npm_path),
        "npm_path": npm_path,
        "codex_version": None,
        "login_status": None,
        "login_ok": False,
        "error": None,
    }

    if not codex_path:
        result["error"] = "Codex CLI wurde nicht gefunden."
        return result

    try:
        version = subprocess.run(
            [codex_path, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if version.returncode == 0:
            result["codex_version"] = (version.stdout or version.stderr).strip()
        else:
            result["codex_version"] = f"unknown: {(version.stderr or version.stdout).strip()}"
    except Exception as err:
        result["codex_version"] = f"error: {err}"

    try:
        login = subprocess.run(
            [codex_path, "login", "status"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        login_output = (login.stdout or login.stderr).strip()
        result["login_status"] = login_output
        result["login_ok"] = login.returncode == 0 and "not" not in login_output.lower()
    except Exception as err:
        result["login_status"] = f"error: {err}"
        result["login_ok"] = False

    return result


def install_codex_with_npm(npm_bin: str = "npm", timeout: int = 180) -> dict[str, Any]:
    npm_path = resolve_binary(npm_bin)
    if not npm_path:
        raise CodexInstallError("npm wurde nicht gefunden. Codex kann nicht automatisch installiert werden.")

    result = subprocess.run(
        [npm_path, "install", "-g", "@openai/codex"],
        capture_output=True,
        text=True,
        timeout=timeout,
    )

    if result.returncode != 0:
        raise CodexInstallError(
            result.stderr.strip()
            or result.stdout.strip()
            or f"npm install failed with exit code {result.returncode}"
        )

    return {
        "ok": True,
        "stdout": result.stdout.strip()[-2000:],
        "stderr": result.stderr.strip()[-2000:],
    }
