"""Stable skill entrypoint: automatically use the installed project virtual environment."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
python = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if python.exists() and Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
    raise SystemExit(subprocess.call([str(python), str(Path(__file__).resolve()), *sys.argv[1:]]))
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("INBROWSER_HOME", str(ROOT / "data"))
try:
    from inbrowser.cli import main
except ModuleNotFoundError:
    print('{"ok":false,"error":{"code":"NOT_INSTALLED","message":"Run python scripts/install.py first."}}')
    raise SystemExit(1)
main()
