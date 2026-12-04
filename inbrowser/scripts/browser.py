"""Stable skill entrypoint: automatically use the installed project virtual environment."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
python = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if not python.exists():
    print(
        '{"ok":false,"error":{"code":"NOT_INSTALLED","message":"Read references/installation.md; project .venv is missing."}}'
    )
    raise SystemExit(1)
if Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
    try:
        raise SystemExit(subprocess.call([str(python), str(Path(__file__).resolve()), *sys.argv[1:]]))
    except OSError:
        print('{"ok":false,"error":{"code":"VENV_UNUSABLE","message":"Run scripts/check_environment.py."}}')
        raise SystemExit(1)
os.environ.setdefault("INBROWSER_HOME", str(ROOT / "data"))
try:
    from inbrowser.cli import main
except ImportError:
    print('{"ok":false,"error":{"code":"NOT_INSTALLED","message":"Run python scripts/install.py first."}}')
    raise SystemExit(1)
main()
