import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def command(*options):
    if os.name == "nt":
        return [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(ROOT / "install.ps1"),
            *options,
        ]
    return ["bash", str(ROOT / "install.sh"), *options]


def test_python_ready_check():
    options = (
        ["-Python", sys.executable, "-Check"] if os.name == "nt" else ["--python", sys.executable, "--check"]
    )
    result = subprocess.run(command(*options), capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PYTHON_READY" in result.stdout


def test_no_python_requires_consent_and_does_not_install(tmp_path):
    env = os.environ.copy()
    env.update(LOCALAPPDATA=str(tmp_path), XDG_DATA_HOME=str(tmp_path))
    missing = str(tmp_path / "not-python")
    options = ["-Python", missing] if os.name == "nt" else ["--python", missing]
    result = subprocess.run(command(*options), env=env, capture_output=True, text=True)
    assert result.returncode == 3, result.stdout + result.stderr
    assert "PYTHON_INSTALL_REQUIRED" in result.stdout
    assert not list(tmp_path.iterdir())


def test_bootstrap_forwards_paths_with_spaces(tmp_path):
    destination = tmp_path / "skills space" / "inbrowser"
    source = ROOT / "inbrowser"
    if os.name == "nt":
        options = [
            "-Python",
            sys.executable,
            "-SourceDir",
            str(source),
            "-Destination",
            str(destination),
            "-FilesOnly",
        ]
    else:
        options = [
            "--python",
            sys.executable,
            "--source-dir",
            str(source),
            "--destination",
            str(destination),
            "--files-only",
        ]
    result = subprocess.run(command(*options), capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (destination / "SKILL.md").exists()
    assert not (destination / ".venv").exists()


def test_standalone_entry_fetches_missing_python_installer(tmp_path):
    destination = tmp_path / "installed"
    env = os.environ.copy()
    env["KSKILLS_INSTALLER_FIXTURE"] = str(ROOT / "install.py")
    if os.name == "nt":
        entry = tmp_path / "install.ps1"
        shutil.copy2(ROOT / "install.ps1", entry)
        harness = tmp_path / "harness.ps1"
        harness.write_text(
            """function Invoke-WebRequest {
    param([switch]$UseBasicParsing, $Uri, $OutFile, $TimeoutSec, $Proxy)
    [System.IO.File]::Copy($env:KSKILLS_INSTALLER_FIXTURE, $OutFile)
}
& "$PSScriptRoot/install.ps1" @args
""",
            encoding="utf-8",
        )
        invocation = [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(harness),
            "-Python",
            sys.executable,
            "-SourceDir",
            str(ROOT / "inbrowser"),
            "-Destination",
            str(destination),
            "-FilesOnly",
        ]
    else:
        entry = tmp_path / "install.sh"
        shutil.copy2(ROOT / "install.sh", entry)
        bin_dir = tmp_path / "bin"
        bin_dir.mkdir()
        downloader = bin_dir / "curl"
        downloader.write_text(
            """#!/bin/sh
while [ "$#" -gt 0 ]; do
    if [ "$1" = --output ]; then cp "$KSKILLS_INSTALLER_FIXTURE" "$2"; exit 0; fi
    shift
done
exit 1
""",
            encoding="utf-8",
        )
        downloader.chmod(0o700)
        env["PATH"] = str(bin_dir) + os.pathsep + env["PATH"]
        invocation = [
            "bash",
            str(entry),
            "--python",
            sys.executable,
            "--source-dir",
            str(ROOT / "inbrowser"),
            "--destination",
            str(destination),
            "--files-only",
        ]
    result = subprocess.run(invocation, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (destination / "SKILL.md").exists()


@pytest.mark.skipif(os.name == "nt" or not shutil.which("bash"), reason="Unix shell syntax")
def test_shell_syntax():
    subprocess.run(["bash", "-n", str(ROOT / "install.sh")], check=True)
