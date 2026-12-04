"""Standard-library bootstrap checks; works before inbrowser dependencies are installed."""

import argparse
import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def requirements(root=ROOT, extras=()):
    # Read the literal arrays in our pyproject, also on Python 3.10 (no tomllib).
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    names = ["dependencies", *extras]
    result = []
    for name in names:
        match = re.search(r"^" + re.escape(name) + r"\s*=\s*(\[[\s\S]*?\])", text, re.M)
        if not match:
            raise ValueError("Missing dependency array: " + name)
        result.extend(ast.literal_eval(match[1]))
    return result


def inspect_environment(root=ROOT, extras=()):
    python = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    report = {
        "python": sys.version.split()[0],
        "python_supported": sys.version_info >= (3, 10),
        "venv_python": str(python),
        "venv_exists": python.exists(),
    }
    if not python.exists():
        return {**report, "ready": False, "code": "VENV_MISSING"}
    program = """import importlib.metadata as m, json, sys
from pip._vendor.packaging.requirements import Requirement
problems=[]
for spec in json.loads(sys.argv[1]):
    r=Requirement(spec)
    if r.marker and not r.marker.evaluate(): continue
    try: version=m.version(r.name)
    except m.PackageNotFoundError:
        problems.append({'package':r.name,'reason':'missing'}); continue
    if version not in r.specifier: problems.append({'package':r.name,'reason':'version_mismatch'})
try:
    import inbrowser.cli
    from pathlib import Path
    if Path(inbrowser.cli.__file__).resolve() != (Path(sys.argv[2]) / 'src/cli.py').resolve():
        problems.append({'package':'inbrowser','reason':'wrong_source'})
except Exception: problems.append({'package':'inbrowser','reason':'import_failed'})
print(json.dumps({'python_supported':sys.version_info >= (3,10),'isolated':sys.prefix!=sys.base_prefix,'problems':problems}))
"""
    try:
        checked = subprocess.run(
            [str(python), "-c", program, json.dumps(requirements(root, extras)), str(root)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if checked.returncode:
            return {**report, "ready": False, "code": "VENV_UNUSABLE"}
        details = json.loads(checked.stdout)
        integrity = subprocess.run([str(python), "-m", "pip", "check"], capture_output=True, timeout=30)
        ready = (
            details["python_supported"]
            and details["isolated"]
            and not details["problems"]
            and not integrity.returncode
        )
        return {
            **report,
            **details,
            "dependency_integrity": not integrity.returncode,
            "ready": ready,
            "code": "PYTHON_READY" if ready else "DEPENDENCIES_INCOMPLETE",
        }
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {**report, "ready": False, "code": "VENV_UNUSABLE"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--media", action="store_true")
    parser.add_argument("--dev", action="store_true")
    args = parser.parse_args()
    result = inspect_environment(extras=[name for name in ("media", "dev") if getattr(args, name)])
    print(json.dumps(result))
    raise SystemExit(0 if result["ready"] else 1)


if __name__ == "__main__":
    main()
