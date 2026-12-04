"""Install into the project venv, reuse local browsers, then verify the requested mode."""

import argparse
import json
import os
import subprocess
import sys
import venv
from pathlib import Path

from check_environment import inspect_environment


def verify(python, root, headless=False, channel=None):
    cmd = [str(python), str(root / "scripts/browser.py"), "browser-check"]
    if headless:
        cmd.append("--headless")
    if channel:
        cmd.extend(["--channel", channel])
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=180)
    try:
        return json.loads(result.stdout)
    except ValueError:
        return {
            "ok": False,
            "error": {
                "code": "BROWSER_CHECK_FAILED",
                "message": "Browser verification did not return a valid result.",
            },
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--media", action="store_true")
    parser.add_argument("--dev", action="store_true")
    parser.add_argument("--skip-browser", action="store_true", help="Install Python dependencies only")
    parser.add_argument("--headless", action="store_true", help="Verify only headless capability")
    parser.add_argument(
        "--allow-browser-install",
        action="store_true",
        help="Authorize downloading bundled Chromium if no browser passes verification",
    )
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error("Python 3.10+ is required")
    root = Path(__file__).resolve().parents[1]
    env = root / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not env.exists():
        venv.EnvBuilder(with_pip=True).create(env)
    elif not python.exists():
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": {
                        "code": "VENV_UNUSABLE",
                        "message": "Existing .venv has no interpreter. Inspect it before rebuilding.",
                    },
                }
            )
        )
        return 1
    extras = [name for name in ("media", "dev") if getattr(args, name)]
    health = inspect_environment(root, extras)
    if not health["ready"]:
        project = str(root) + ("[" + ",".join(extras) + "]" if extras else "")
        subprocess.run([str(python), "-m", "pip", "install", "-e", project], check=True)
        health = inspect_environment(root, extras)
        if not health["ready"]:
            print(json.dumps(health))
            return 1
    if args.skip_browser:
        print(json.dumps({"ok": True, "result": {"status": "DEPENDENCIES_INSTALLED"}}))
        return 0
    result = verify(python, root, args.headless)
    if not result.get("ok"):
        eligible = result.get("error", {}).get("details", {}).get("chromium_install_recommended", False)
        if eligible and args.allow_browser_install:
            subprocess.run([str(python), "-m", "playwright", "install", "chromium"], check=True)
            result = verify(python, root, args.headless, "chromium")
        elif eligible:
            result["error"]["installation_authorization_required"] = True
            result["error"]["next_step"] = "Obtain authorization, then rerun with --allow-browser-install."
    if result.get("ok"):
        result["result"]["status"] = "READY"
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.SubprocessError):
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": {
                        "code": "INSTALL_FAILED",
                        "message": "Installation failed. Inspect the failed step before retrying.",
                    },
                }
            )
        )
        raise SystemExit(1)
