from __future__ import annotations

from datetime import datetime
import json
import os
import pty
import re
import selectors
import shutil
import signal
import subprocess
import time
from typing import Any

from .install import COMMON_CODEX_PATHS


ANSI_RE = re.compile(
    r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"
    r"|\x1b[P^_][^\x1b]*(?:\x1b\\)"
    r"|\x1b\[[0-?]*[ -/]*[@-~]"
    r"|\x1b[@-Z\\-_]"
)
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

MONTHS = {
    "jan": 1, "january": 1, "januar": 1,
    "feb": 2, "february": 2, "februar": 2,
    "mar": 3, "march": 3, "mär": 3, "maerz": 3, "märz": 3,
    "apr": 4, "april": 4,
    "may": 5, "mai": 5,
    "jun": 6, "june": 6, "juni": 6,
    "jul": 7, "july": 7, "juli": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "okt": 10, "october": 10, "oktober": 10,
    "nov": 11, "november": 11,
    "dec": 12, "dez": 12, "december": 12, "dezember": 12,
}


class CodexCliError(RuntimeError):
    pass


def _resolve_codex_bin(codex_bin: str) -> str:
    if os.path.sep in codex_bin:
        if os.path.exists(codex_bin):
            return codex_bin
        raise CodexCliError(f"Codex binary not found: {codex_bin}")

    resolved = shutil.which(codex_bin)
    if resolved:
        return resolved

    for candidate in COMMON_CODEX_PATHS:
        if os.path.exists(candidate):
            return candidate

    raise CodexCliError(f"Codex binary not found in PATH: {codex_bin}")


def fetch_status_from_codex(codex_bin: str = "codex", timeout: int = 25) -> dict[str, Any]:
    app_server_error: Exception | None = None

    try:
        return fetch_status_from_app_server(codex_bin, timeout)
    except Exception as err:
        app_server_error = err

    try:
        return fetch_status_from_tui(codex_bin, timeout)
    except Exception as err:
        raise CodexCliError(f"App server failed: {app_server_error}; TUI failed: {err}") from err


def fetch_status_from_app_server(codex_bin: str = "codex", timeout: int = 25) -> dict[str, Any]:
    resolved = _resolve_codex_bin(codex_bin)
    proc = subprocess.Popen(
        [resolved, "app-server", "--listen", "stdio://"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    if not proc.stdin or not proc.stdout or not proc.stderr:
        raise CodexCliError("Could not open Codex app-server stdio pipes")

    selector = selectors.DefaultSelector()
    selector.register(proc.stdout, selectors.EVENT_READ, "stdout")
    selector.register(proc.stderr, selectors.EVENT_READ, "stderr")

    responses: dict[int, Any] = {}
    errors: list[str] = []

    def send(request: dict[str, Any]) -> None:
        proc.stdin.write(json.dumps(request) + "\n")
        proc.stdin.flush()

    def collect_until(wanted_ids: set[int], deadline: float) -> None:
        while not wanted_ids.issubset(responses) and time.monotonic() < deadline:
            if proc.poll() is not None:
                break

            events = selector.select(timeout=0.2)
            for key, _ in events:
                line = key.fileobj.readline()
                if not line:
                    continue

                if key.data == "stderr":
                    cleaned = clean_terminal(line)
                    if cleaned:
                        errors.append(cleaned)
                    continue

                try:
                    message = json.loads(line)
                except json.JSONDecodeError:
                    cleaned = clean_terminal(line)
                    if cleaned:
                        errors.append(cleaned)
                    continue

                message_id = message.get("id")
                if isinstance(message_id, int):
                    responses[message_id] = message

    deadline = time.monotonic() + timeout

    try:
        send(
            {
                "id": 1,
                "method": "initialize",
                "params": {
                    "clientInfo": {
                        "name": "homeassistant-codex-status",
                        "title": "Home Assistant Codex Status",
                        "version": "0.1",
                    },
                    "capabilities": {
                        "experimentalApi": True,
                        "requestAttestation": False,
                        "optOutNotificationMethods": [],
                    },
                },
            }
        )
        collect_until({1}, deadline)

        send({"id": 2, "method": "account/read", "params": {"refreshToken": False}})
        send({"id": 3, "method": "account/rateLimits/read", "params": None})
        collect_until({2, 3}, deadline)
    except Exception as err:
        raise CodexCliError(f"Codex app-server request failed: {err}") from err
    finally:
        try:
            selector.unregister(proc.stdout)
            selector.unregister(proc.stderr)
        except Exception:
            pass

        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()

    if 3 not in responses:
        detail = "; ".join(errors[-5:]) or f"exit code {proc.poll()}"
        raise CodexCliError(f"Codex app-server did not return rate limits: {detail}")

    init_response = _response_result(responses.get(1), "initialize")
    account_response = _response_result(responses.get(2), "account/read")
    limits_response = _response_result(responses[3], "account/rateLimits/read")
    data = parse_app_server_status(account_response, limits_response)
    if isinstance(init_response, dict):
        version = re.search(r"/([0-9]+(?:\.[0-9]+)+)", str(init_response.get("userAgent", "")))
        if version:
            data["version"] = version.group(1)

    if not data:
        raise CodexCliError(f"Codex app-server returned no usable rate limits: {limits_response}")

    return data


def _response_result(message: Any, method: str) -> Any:
    if not isinstance(message, dict):
        raise CodexCliError(f"Codex app-server returned no response for {method}")

    if "error" in message:
        raise CodexCliError(f"Codex app-server {method} error: {message['error']}")

    if "result" in message:
        return message["result"]

    return message


def parse_app_server_status(account_response: Any, limits_response: Any) -> dict[str, Any]:
    data: dict[str, Any] = {}

    account = _unwrap_result(account_response).get("account")
    if isinstance(account, dict):
        account_type = account.get("type")
        if account_type == "chatgpt":
            if account.get("email"):
                data["account"] = str(account["email"])
            if account.get("planType"):
                data["plan"] = str(account["planType"])
        elif account_type:
            data["account"] = str(account_type)

    response = _unwrap_result(limits_response)
    snapshots: list[dict[str, Any]] = []

    rate_limits = response.get("rateLimits")
    if isinstance(rate_limits, dict):
        snapshots.append(rate_limits)

    by_id = response.get("rateLimitsByLimitId")
    if isinstance(by_id, dict):
        snapshots.extend(value for value in by_id.values() if isinstance(value, dict))

    for snapshot in snapshots:
        for window in (snapshot.get("primary"), snapshot.get("secondary")):
            if not isinstance(window, dict):
                continue

            duration = window.get("windowDurationMins")
            if duration == 300:
                _add_window(data, "five_hour", window)
            elif duration == 10080:
                _add_window(data, "weekly", window)

    if "five_hour_remaining_percent" not in data and "weekly_remaining_percent" not in data:
        raise CodexCliError(f"Could not find 5h or weekly windows in app-server response: {response}")

    return data


def _unwrap_result(value: Any) -> dict[str, Any]:
    if isinstance(value, dict) and isinstance(value.get("result"), dict):
        return value["result"]
    if isinstance(value, dict):
        return value
    return {}


def _add_window(data: dict[str, Any], prefix: str, window: dict[str, Any]) -> None:
    used = window.get("usedPercent")
    if isinstance(used, (int, float)):
        used_percent = max(0.0, min(100.0, float(used)))
        data[f"{prefix}_used_percent"] = round(used_percent, 2)
        data[f"{prefix}_remaining_percent"] = round(100.0 - used_percent, 2)

    reset = _timestamp_from_epoch(window.get("resetsAt"))
    if reset:
        data[f"{prefix}_reset"] = reset


def _timestamp_from_epoch(value: Any) -> str | None:
    if not isinstance(value, (int, float)) or value <= 0:
        return None

    timestamp = float(value)
    if timestamp > 10_000_000_000:
        timestamp = timestamp / 1000.0

    try:
        return datetime.fromtimestamp(timestamp).astimezone().isoformat()
    except (OSError, OverflowError, ValueError):
        return None


def fetch_status_from_tui(codex_bin: str = "codex", timeout: int = 25) -> dict[str, Any]:
    resolved = _resolve_codex_bin(codex_bin)

    master_fd, slave_fd = pty.openpty()

    env = os.environ.copy()
    env.setdefault("TERM", "xterm-256color")
    env.setdefault("COLUMNS", "180")
    env.setdefault("LINES", "45")

    proc = subprocess.Popen(
        [resolved, "--no-alt-screen"],
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        env=env,
        close_fds=True,
        start_new_session=True,
    )

    os.close(slave_fd)

    output = bytearray()
    selector = selectors.DefaultSelector()
    selector.register(master_fd, selectors.EVENT_READ)

    started = time.monotonic()
    next_status_at = 2.0
    parsed_data: dict[str, Any] | None = None

    try:
        while True:
            elapsed = time.monotonic() - started

            if elapsed > timeout:
                break

            cleaned_output = clean_terminal(output.decode("utf-8", errors="replace"))
            ready = (
                "Tip:" in cleaned_output
                or "/fast" in cleaned_output
                or "How can" in cleaned_output
                or elapsed >= 6.0
            )

            if ready and elapsed >= next_status_at:
                try:
                    os.write(master_fd, b"\x15/status\n")
                except OSError:
                    break
                next_status_at = min(timeout + 1, elapsed + 5.0)

            events = selector.select(timeout=0.2)
            for key, _ in events:
                try:
                    chunk = os.read(key.fd, 4096)
                except OSError:
                    chunk = b""

                if chunk:
                    output.extend(chunk)
                    try:
                        data = parse_codex_status(output.decode("utf-8", errors="replace"))
                    except CodexCliError:
                        pass
                    else:
                        parsed_data = data
                        if (
                            "five_hour_remaining_percent" in data
                            and "weekly_remaining_percent" in data
                        ):
                            return data

            if proc.poll() is not None:
                break

    finally:
        try:
            selector.unregister(master_fd)
        except Exception:
            pass

        try:
            os.close(master_fd)
        except Exception:
            pass

        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except Exception:
                proc.terminate()

            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except Exception:
                    proc.kill()

    if parsed_data:
        return parsed_data

    raw = output.decode("utf-8", errors="replace")
    try:
        return parse_codex_status(raw)
    except CodexCliError as err:
        cleaned = clean_terminal(raw)
        if cleaned:
            raise CodexCliError(f"{err}: {cleaned[-1000:]}") from err
        raise CodexCliError("Timed out while waiting for Codex status output") from err


def clean_terminal(text: str) -> str:
    text = ANSI_RE.sub("", text)
    text = text.replace("\r", "\n")
    text = CONTROL_RE.sub("", text)

    lines: list[str] = []
    cursor_dump: list[str] = []
    for line in text.splitlines():
        line = re.sub(r"[│┃┆┇┊┋║╎╏]", " ", line)
        line = re.sub(r"[┌┐└┘─━═╔╗╚╝╭╮╰╯]", " ", line)
        line = re.sub(r"\s+", " ", line).strip()
        cursor_char = re.fullmatch(r"\d{1,3}\s+(.{1})", line)
        if cursor_char:
            cursor_dump.append(cursor_char.group(1))
            continue

        if cursor_dump:
            lines.append("".join(cursor_dump))
            cursor_dump = []

        if line and not re.fullmatch(r"[⠁-⣿]\s*config(?:0;?)?", line):
            lines.append(line)

    if cursor_dump:
        lines.append("".join(cursor_dump))

    return "\n".join(lines)


def first_match(text: str, pattern: str) -> re.Match[str] | None:
    return re.search(pattern, text, re.I | re.M | re.S)


def parse_reset(value: str) -> str | None:
    match = re.search(r"(\d{1,2}):(\d{2})\s*on\s*(\d{1,2})\s*([A-Za-zÄÖÜäöü]+)", value, re.I)
    if not match:
        return None

    hour = int(match.group(1))
    minute = int(match.group(2))
    day = int(match.group(3))
    month_name = match.group(4).lower()
    month = MONTHS.get(month_name)

    if not month:
        return None

    now = datetime.now().astimezone()
    year = now.year

    reset = datetime(year, month, day, hour, minute, tzinfo=now.tzinfo)

    if reset < now.replace(hour=0, minute=0, second=0, microsecond=0):
        reset = datetime(year + 1, month, day, hour, minute, tzinfo=now.tzinfo)

    return reset.isoformat()


def parse_codex_status(raw: str) -> dict[str, Any]:
    text = clean_terminal(raw)
    compact = re.sub(r"\s+", "", text)
    data: dict[str, Any] = {}

    version = first_match(text, r"OpenAI Codex\s*\(v?([0-9][^)]+)\)")
    if version:
        data["version"] = version.group(1).strip()

    model = first_match(text, r"Model:\s*([^\n(]+)")
    if model:
        data["model"] = model.group(1).strip()

    account = first_match(text, r"Account:\s*([^\n]+)")
    if account:
        account_raw = account.group(1).strip()
        plan_match = re.search(r"\(([^)]+)\)", account_raw)
        if plan_match:
            data["plan"] = plan_match.group(1).strip()
            account_raw = re.sub(r"\s*\([^)]+\)\s*", "", account_raw).strip()
        data["account"] = account_raw

    five = first_match(text, r"5h\s+limit:\s*.*?(\d{1,3})\s*%\s*left\s*\(resets\s*([^)]+)\)")
    if not five:
        five = first_match(compact, r"5hlimit:.*?(\d{1,3})%left\(resets([^)]+)\)")
    if five:
        remaining = int(five.group(1))
        data["five_hour_remaining_percent"] = remaining
        data["five_hour_used_percent"] = max(0, min(100, 100 - remaining))
        reset = parse_reset(five.group(2))
        if reset:
            data["five_hour_reset"] = reset

    weekly = first_match(text, r"Weekly\s+limit:\s*.*?(\d{1,3})\s*%\s*left\s*\(resets\s*([^)]+)\)")
    if not weekly:
        weekly = first_match(compact, r"Weeklylimit:.*?(\d{1,3})%left\(resets([^)]+)\)")
    if weekly:
        remaining = int(weekly.group(1))
        data["weekly_remaining_percent"] = remaining
        data["weekly_used_percent"] = max(0, min(100, 100 - remaining))
        reset = parse_reset(weekly.group(2))
        if reset:
            data["weekly_reset"] = reset

    if "five_hour_remaining_percent" not in data and "weekly_remaining_percent" not in data:
        raise CodexCliError("Could not parse Codex /status output")

    return data
