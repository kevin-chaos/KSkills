import importlib.util
import json
import stat
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("kskills_install", ROOT / "install.py")
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


@pytest.fixture
def source(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    files = {
        "SKILL.md": "---\nname: inbrowser\n---\n",
        "pyproject.toml": "# fixture\n",
        "scripts/install.py": "print('fixture dependencies installed')\n",
        "scripts/browser.py": "# fixture\n",
    }
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(content, encoding="utf-8")
    return root


def args(source, target, *more):
    return installer.parser().parse_args(
        ["--source-dir", str(source), "--destination", str(target), "--files-only", *more]
    )


def test_fresh_install_special_paths_and_no_runtime_copy(source, tmp_path):
    (source / "data").mkdir()
    (source / "data/secret.json").write_text("private")
    (source / installer.STATE).write_text("old metadata")
    (source / (installer.STATE + ".tmp")).write_text("incomplete metadata")
    target = tmp_path / "skills space 中文" / "inbrowser"
    result = installer.run(args(source, target))
    assert result["status"] == "FILES_INSTALLED"
    assert (target / "SKILL.md").exists()
    assert not (target / "data").exists()
    assert not (target / (installer.STATE + ".tmp")).exists()
    assert json.loads((target / installer.STATE).read_text())["files"]


def test_archive_checksum_is_not_silently_ignored_for_local_source(source, tmp_path):
    options = args(source, tmp_path / "installed", "--sha256", "0" * 64)
    with pytest.raises(installer.InstallError, match="verifies archives"):
        installer.run(options)


def test_update_preserves_accounts_and_environment_removes_obsolete(source, tmp_path):
    target = tmp_path / "installed"
    (source / "obsolete.py").write_text("old")
    installer.run(args(source, target))
    for relative in ("data/accounts/a.json", ".venv/preserved.txt", "notes.txt"):
        path = target / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("preserve")
    (source / "obsolete.py").unlink()
    (source / "new.py").write_text("new")
    installer.run(args(source, target))
    assert not (target / "obsolete.py").exists()
    for relative in ("data/accounts/a.json", ".venv/preserved.txt", "notes.txt"):
        assert (target / relative).read_text() == "preserve"


def test_local_edits_are_not_overwritten(source, tmp_path):
    target = tmp_path / "installed"
    installer.run(args(source, target))
    (target / "SKILL.md").write_text("local modification")
    with pytest.raises(installer.InstallError, match="Locally modified"):
        installer.run(args(source, target))
    assert (target / "SKILL.md").read_text() == "local modification"


def test_existing_install_requires_explicit_adoption(source, tmp_path):
    target = tmp_path / "installed"
    target.mkdir()
    (target / "user.txt").write_text("keep")
    with pytest.raises(installer.InstallError, match="unmanaged"):
        installer.run(args(source, target))
    installer.run(args(source, target, "--adopt-existing"))
    assert (target / "user.txt").read_text() == "keep"


def test_dependency_failure_can_resume_without_losing_data(source, tmp_path, monkeypatch):
    target = tmp_path / "installed"
    options = args(source, target)
    options.files_only = False

    def fail(*a, **kw):
        raise installer.subprocess.CalledProcessError(1, "fixture")

    monkeypatch.setattr(installer.subprocess, "run", fail)
    with pytest.raises(installer.InstallError, match="environment setup"):
        installer.run(options)
    assert json.loads((target / installer.STATE).read_text())["status"] == "DEPENDENCIES_FAILED"
    options.files_only = True
    assert installer.run(options)["status"] == "FILES_INSTALLED"


def test_failed_source_write_rolls_back(source, tmp_path, monkeypatch):
    target = tmp_path / "installed"
    installer.run(args(source, target))
    before = (target / "SKILL.md").read_bytes()
    (source / "SKILL.md").write_text("---\nname: inbrowser\n---\nupdated")

    def fail(*a, **kw):
        raise OSError("simulated disk failure")

    monkeypatch.setattr(installer, "write_state", fail)
    with pytest.raises(OSError):
        installer.run(args(source, target))
    assert (target / "SKILL.md").read_bytes() == before


@pytest.mark.parametrize("path", ["../escape", "/absolute", "a/../../escape", "C:/escape", "a\\escape"])
def test_zip_traversal_rejected(tmp_path, path):
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr(path, "bad")
    if "\\" in path:
        # ZipFile normalizes Windows separators when writing; emulate a hostile external ZIP.
        archive.write_bytes(archive.read_bytes().replace(path.replace("\\", "/").encode(), path.encode()))
    with pytest.raises(installer.InstallError, match="Unsafe"):
        installer.unpack(archive, tmp_path / "output", "inbrowser")


def test_zip_symlink_rejected(tmp_path):
    archive = tmp_path / "bad.zip"
    entry = zipfile.ZipInfo("inbrowser/alias")
    entry.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr(entry, "../../secret")
    with pytest.raises(installer.InstallError, match="symbolic"):
        installer.unpack(archive, tmp_path / "output", "inbrowser")


def test_local_archive_install_and_checksum(source, tmp_path):
    archive = tmp_path / "source.zip"
    with zipfile.ZipFile(archive, "w") as output:
        for path in source.rglob("*"):
            if path.is_file():
                output.write(path, "KSkills-main/inbrowser/" + path.relative_to(source).as_posix())
    options = installer.parser().parse_args(
        [
            "--archive",
            str(archive),
            "--destination",
            str(tmp_path / "out"),
            "--files-only",
            "--sha256",
            "0" * 64,
        ]
    )
    with pytest.raises(installer.InstallError, match="SHA-256"):
        installer.run(options)
    options.sha256 = installer.digest(archive)
    assert installer.run(options)["status"] == "FILES_INSTALLED"


def test_corrupt_source_leaves_existing_install_untouched(source, tmp_path):
    target = tmp_path / "installed"
    installer.run(args(source, target))
    (source / "scripts/browser.py").unlink()
    with pytest.raises(installer.InstallError, match="Incomplete"):
        installer.run(args(source, target))
    assert (target / "scripts/browser.py").exists()


def test_active_runtime_prevents_update(source, tmp_path):
    target = tmp_path / "installed"
    installer.run(args(source, target))
    (target / "data/runtime").mkdir(parents=True)
    (target / "data/runtime/server.json").write_text("{}")
    with pytest.raises(installer.InstallError, match="Stop inbrowser"):
        installer.run(args(source, target))


def test_download_retry_and_integrity(tmp_path, monkeypatch):
    import io

    attempts = []

    class Response(io.BytesIO):
        def geturl(self):
            return "https://example.com/source.zip"

    def response(*a, **kw):
        attempts.append(1)
        if len(attempts) < 3:
            raise OSError("interrupted")
        return Response(b"test archive")

    monkeypatch.setattr(installer.urllib.request, "urlopen", response)
    monkeypatch.setattr(installer.time, "sleep", lambda _: None)
    result = installer.download("https://example.com/source.zip", tmp_path / "source.zip")
    assert len(attempts) == 3 and result == installer.digest(tmp_path / "source.zip")
    with pytest.raises(installer.InstallError, match="SHA-256"):
        installer.download("https://example.com/source.zip", tmp_path / "source.zip", "0" * 64)


def test_concurrent_install_is_rejected(tmp_path):
    target = tmp_path / "installed"
    with installer.install_lock(target):
        with pytest.raises(installer.InstallError, match="Another installer"):
            with installer.install_lock(target):
                pass

def test_browser_install_authorization_forwarded_without_duplicate_probe(source, tmp_path, monkeypatch):
    options = args(source, tmp_path / 'installed', '--allow-browser-install', '--headless')
    options.files_only = False
    calls = []
    monkeypatch.setattr(installer.subprocess, 'run', lambda command, **kwargs: calls.append(command))
    assert installer.run(options)['status'] == 'READY'
    assert len(calls) == 1
    assert '--allow-browser-install' in calls[0]
    assert '--headless' in calls[0]
