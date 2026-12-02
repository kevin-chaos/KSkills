import argparse
import asyncio
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time

import httpx
from filelock import FileLock

from .protocol import BrowserError, failure, success
from .storage import data_home, read_json


def parser():
    p = argparse.ArgumentParser(
        prog="inbrowser", description="Agent-controlled local browser; results are JSON."
    )
    p.add_argument("--data-dir", help="Override INBROWSER_HOME and project/data")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("doctor", "start", "stop", "accounts", "sessions", "serve"):
        sub.add_parser(name)
    add = sub.add_parser("account-add")
    add.add_argument("--account", required=True)
    add.add_argument("--label", required=True)
    add.add_argument("--url", required=True)
    add.add_argument("--alias", action="append", default=[])
    op = sub.add_parser("open")
    op.add_argument("--account")
    op.add_argument("--url")
    op.add_argument("--task")
    op.add_argument("--headless", action="store_true")
    op.add_argument("--channel", choices=["chrome", "msedge"])
    for name in (
        "status",
        "close",
        "snapshot",
        "navigate",
        "click",
        "fill",
        "press",
        "select",
        "scroll",
        "wait",
        "tab-new",
        "tab-select",
        "tab-close",
        "extract",
        "screenshot",
        "login",
        "resume",
        "download",
        "media-list",
        "media-download",
    ):
        sp = sub.add_parser(name)
        sp.add_argument("--session", required=True)
        if name in ("navigate", "tab-new", "login"):
            sp.add_argument("--url", required=name == "navigate")
        if name in ("click", "fill", "press", "select"):
            sp.add_argument("--ref", required=True)
        if name == "fill":
            sp.add_argument("--text", required=True)
        if name == "press":
            sp.add_argument("--key", required=True)
        if name == "select":
            sp.add_argument("--value", required=True)
        if name == "scroll":
            sp.add_argument("--x", type=int, default=0)
            sp.add_argument("--y", type=int, default=700)
        if name == "wait":
            sp.add_argument("--milliseconds", type=int, default=500)
        if name == "tab-select":
            sp.add_argument("--tab", required=True)
        if name == "resume":
            sp.add_argument("--confirm-account", required=True)
        if name == "extract":
            sp.add_argument("--kind", choices=["text", "links", "tables"], default="text")
            sp.add_argument("--selector")
            sp.add_argument("--format", choices=["json", "md"])
            sp.add_argument("--filename")
        if name == "screenshot":
            group = sp.add_mutually_exclusive_group()
            group.add_argument("--full-page", action="store_true")
            group.add_argument("--ref")
            group.add_argument("--clip", type=float, nargs=4, metavar=("X", "Y", "WIDTH", "HEIGHT"))
            sp.add_argument("--filename")
        if name in ("download", "media-download"):
            group = sp.add_mutually_exclusive_group(required=True)
            group.add_argument("--url")
            group.add_argument("--ref" if name == "download" else "--media")
            sp.add_argument("--max-bytes", type=int, default=1073741824)
            if name == "download":
                sp.add_argument("--filename")
            else:
                sp.add_argument("--audio-only", action="store_true")
                sp.add_argument("--format")
                sp.add_argument("--timeout", type=int, default=1800)
    for name in ("download-status", "download-cancel"):
        sp = sub.add_parser(name)
        sp.add_argument("--job", required=True)
    return p


def request(home, command, args, timeout=120):
    state = read_json(home / "runtime" / "server.json")
    with httpx.Client(trust_env=False, timeout=timeout) as client:
        response = client.post(
            f"http://127.0.0.1:{int(state['port'])}/command",
            headers={"Authorization": "Bearer " + state["token"]},
            json={"command": command, "args": args},
        )
        response.raise_for_status()
        return response.json()


def reachable(home):
    try:
        return request(home, "ping", {}, timeout=1).get("ok", False)
    except (OSError, ValueError, KeyError, httpx.HTTPError):
        return False


def start(home):
    runtime = home / "runtime"
    runtime.mkdir(parents=True, exist_ok=True, mode=0o700)
    with FileLock(str(runtime / "start.lock"), timeout=30):
        if reachable(home):
            return
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True
        env = os.environ.copy()
        env["INBROWSER_HOME"] = str(home)
        subprocess.Popen(
            [sys.executable, "-m", "inbrowser.cli", "serve"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=env,
            **kwargs,
        )
        for _ in range(100):
            if reachable(home):
                return
            time.sleep(0.1)
        raise BrowserError(
            "SERVER_START_FAILED", "Could not start service; run the serve command in foreground to diagnose."
        )


def doctor(home):
    from pathlib import Path

    import keyring
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = Path(pw.chromium.executable_path)
    return {
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
        "data_dir": str(home),
        "chromium_installed": browser.exists(),
        "chromium_path": str(browser),
        "media_installed": importlib.util.find_spec("yt_dlp") is not None,
        "ffmpeg": shutil.which("ffmpeg"),
        "keyring_backend": type(keyring.get_keyring()).__module__,
        "environment_key_set": bool(os.environ.get("INBROWSER_KEY")),
        "service_running": reachable(home),
    }


def main():
    args = vars(parser().parse_args())
    command = args.pop("command")
    directory = args.pop("data_dir")
    if directory:
        os.environ["INBROWSER_HOME"] = directory
    home = data_home()
    try:
        if command == "serve":
            from .server import serve

            asyncio.run(serve(home))
            return
        if command == "doctor":
            result = success(doctor(home))
        elif command == "stop" and not reachable(home):
            result = success({"stopped": True})
        else:
            start(home)
            result = request(home, "ping" if command == "start" else command, args)
    except BrowserError as e:
        result = failure(e.code, str(e))
    except httpx.TimeoutException:
        result = failure(
            "CLIENT_TIMEOUT",
            "Request timed out; operation may still be running. Inspect status before retrying.",
        )
    except Exception:
        result = failure("SERVICE_ERROR", "Cannot communicate with service; run doctor or serve to diagnose.")
    print(json.dumps(result, ensure_ascii=False))
    if not result["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
