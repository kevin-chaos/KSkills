"""Idempotent local installation; does not execute remote shell scripts or modify global Python."""

import argparse
import os
import subprocess
import sys
import venv
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Install inbrowser into its own .venv")
    parser.add_argument("--media", action="store_true", help="Also install yt-dlp; install FFmpeg separately")
    parser.add_argument("--dev", action="store_true", help="Install development dependencies")
    parser.add_argument(
        "--skip-browser", action="store_true", help="Use existing Chrome/Edge or install later"
    )
    parser.add_argument(
        "--with-deps", action="store_true", help="Install Linux browser system packages (may need admin)"
    )
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error("Python 3.10+ is required")
    root = Path(__file__).resolve().parents[1]
    env = root / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        venv.EnvBuilder(with_pip=True).create(env)
    extras = [name for name in ("media", "dev") if getattr(args, name)]
    project = str(root) + ("[" + ",".join(extras) + "]" if extras else "")
    subprocess.run([str(python), "-m", "pip", "install", "-e", project], check=True)
    if not args.skip_browser:
        cmd = [str(python), "-m", "playwright", "install"]
        if args.with_deps:
            cmd.append("--with-deps")
        subprocess.run([*cmd, "chromium"], check=True)
    subprocess.run([str(python), str(root / "scripts/browser.py"), "doctor"], check=True)
    print("Installed. Run: python scripts/browser.py --help")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        print(
            "Installation step failed. Check the preceding output and network/proxy settings, "
            "then rerun this script; the virtual environment can be reused.",
            file=sys.stderr,
        )
        raise SystemExit(error.returncode) from None
