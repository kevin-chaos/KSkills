import importlib.util
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def installer(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("skill_install", SCRIPTS / "install.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("allow", "eligible", "ready", "downloads", "exit_code"),
    [
        (False, True, False, 0, 1),
        (True, True, False, 1, 0),
        (True, False, False, 0, 1),
        (True, True, True, 0, 0),
    ],
)
def test_install_authorization_and_environment_boundaries(
    installer, monkeypatch, tmp_path, allow, eligible, ready, downloads, exit_code
):
    # Isolate all installation side effects; never download software in unit tests.
    root = tmp_path
    (root / "scripts").mkdir()
    python = root / ".venv" / ("Scripts/python.exe" if installer.os.name == "nt" else "bin/python")
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.setattr(installer, "__file__", str(root / "scripts/install.py"))
    monkeypatch.setattr(installer, "inspect_environment", lambda *args: {"ready": True})
    monkeypatch.setattr(
        installer.sys, "argv", ["install.py"] + (["--allow-browser-install"] if allow else [])
    )
    failure = {"ok": False, "error": {"details": {"chromium_install_recommended": eligible}}}
    success = {"ok": True, "result": {"verified": True, "channel": "msedge"}}
    verify = Mock(side_effect=[success] if ready else [failure, success])
    monkeypatch.setattr(installer, "verify", verify)
    run = Mock()
    monkeypatch.setattr(installer.subprocess, "run", run)
    assert installer.main() == exit_code
    assert run.call_count == downloads
    if downloads:
        assert run.call_args.args[0][-3:] == ["playwright", "install", "chromium"]
        assert verify.call_args.args[-1] == "chromium"


def test_environment_check_reads_manifest_and_handles_missing_venv(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import check_environment

    result = check_environment.inspect_environment(tmp_path)
    assert result["code"] == "VENV_MISSING"
    assert not result["ready"]
    (tmp_path / "pyproject.toml").write_text('dependencies = ["demo>=2"]\nmedia = ["video>=3"]\n')
    assert check_environment.requirements(tmp_path, ["media"]) == ["demo>=2", "video>=3"]


def test_environment_check_handles_broken_interpreter(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import check_environment

    python = (
        tmp_path / ".venv" / ("Scripts/python.exe" if check_environment.os.name == "nt" else "bin/python")
    )
    python.parent.mkdir(parents=True)
    python.touch()
    (tmp_path / "pyproject.toml").write_text("dependencies = []\n")
    monkeypatch.setattr(check_environment.subprocess, "run", Mock(side_effect=OSError("broken")))
    assert check_environment.inspect_environment(tmp_path)["code"] == "VENV_UNUSABLE"


def test_environment_reports_mismatched_dependencies(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import check_environment

    python = (
        tmp_path / ".venv" / ("Scripts/python.exe" if check_environment.os.name == "nt" else "bin/python")
    )
    python.parent.mkdir(parents=True)
    python.touch()
    (tmp_path / "pyproject.toml").write_text('dependencies = ["demo>=2"]\n')
    checked = Mock(
        returncode=0,
        stdout=json.dumps(
            {
                "python_supported": True,
                "isolated": True,
                "problems": [{"package": "demo", "reason": "version_mismatch"}],
            }
        ),
    )
    monkeypatch.setattr(check_environment.subprocess, "run", Mock(side_effect=[checked, Mock(returncode=1)]))
    result = check_environment.inspect_environment(tmp_path)
    assert result["code"] == "DEPENDENCIES_INCOMPLETE"
    assert not result["dependency_integrity"]
