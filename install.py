"""Install a Skill without Git or Codex's installer. Python standard library only."""

import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

STATE = ".kskills-install.json"
EXCLUDED = {
    "data",
    ".venv",
    ".git",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    STATE,
    STATE + ".tmp",
}
REQUIRED = {"SKILL.md", "pyproject.toml", "scripts/install.py", "scripts/browser.py"}


class InstallError(Exception):
    pass


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_relative(value):
    path = PurePosixPath(value)
    if (
        not value
        or "\\" in value
        or path.is_absolute()
        or ".." in path.parts
        or any(":" in part or part.endswith((".", " ")) for part in path.parts)
    ):
        raise InstallError("Unsafe relative path: " + value)
    return path


def excluded(path):
    return any(p in EXCLUDED or p.endswith(".egg-info") or p.startswith(".env") for p in path.parts)


def inside(target, relative):
    path = target.joinpath(*safe_relative(relative).parts)
    if not path.resolve().is_relative_to(target.resolve()):
        raise InstallError("Path escapes installation directory: " + relative)
    for parent in (path, *path.parents):
        if parent == target.parent:
            break
        if parent.is_symlink() or getattr(parent, "is_junction", lambda: False)():
            raise InstallError("Symlink/junction in installation path: " + relative)
    return path


def download(url, destination, expected_sha=None):
    if urllib.parse.urlparse(url).scheme != "https":
        raise InstallError("Downloads require HTTPS.")
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "KSkills-installer"})
            with urllib.request.urlopen(request, timeout=30) as response, destination.open("wb") as output:
                if urllib.parse.urlparse(response.geturl()).scheme != "https":
                    raise InstallError("Refusing an insecure download redirect.")
                size = 0
                while chunk := response.read(1024 * 1024):
                    size += len(chunk)
                    if size > 128 * 1024 * 1024:
                        raise InstallError("Source archive exceeds 128 MiB.")
                    output.write(chunk)
            break
        except (OSError, TimeoutError):
            if attempt == 2:
                raise InstallError(
                    "Source download failed after 3 attempts. Check connectivity/source."
                ) from None
            time.sleep(attempt + 1)
    actual = digest(destination)
    if expected_sha and actual != expected_sha.lower():
        raise InstallError("Source archive SHA-256 does not match.")
    return actual


def unpack(archive, destination, skill):
    with zipfile.ZipFile(archive) as source:
        entries = source.infolist()
        if len(entries) > 10000 or sum(e.file_size for e in entries) > 512 * 1024 * 1024:
            raise InstallError("Source archive is too large.")
        for entry in entries:
            safe_relative(entry.orig_filename.rstrip("/"))
            safe_relative(entry.filename.rstrip("/"))
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise InstallError("Archive contains a symbolic link.")
        roots = [
            PurePosixPath(e.filename).parent
            for e in entries
            if PurePosixPath(e.filename).name == "SKILL.md" and PurePosixPath(e.filename).parent.name == skill
        ]
        if len(roots) != 1:
            raise InstallError("Archive must contain exactly one " + skill + "/SKILL.md.")
        prefix = roots[0]
        seen = set()
        for entry in entries:
            path = PurePosixPath(entry.filename)
            if not path.is_relative_to(prefix) or entry.is_dir():
                continue
            relative = path.relative_to(prefix)
            if excluded(relative):
                continue
            key = relative.as_posix().casefold()
            if key in seen:
                raise InstallError("Duplicate archive path: " + str(relative))
            seen.add(key)
            output = inside(destination, relative.as_posix())
            output.parent.mkdir(parents=True, exist_ok=True)
            with source.open(entry) as reader, output.open("xb") as writer:
                shutil.copyfileobj(reader, writer)


def copy_source(source, destination):
    if not source.is_dir():
        raise InstallError("Source directory does not exist.")
    for directory, folders, files in os.walk(source, followlinks=False):
        folders[:] = [f for f in folders if not excluded(PurePosixPath(f))]
        for name in [*folders, *files]:
            path = Path(directory) / name
            if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
                raise InstallError("Source contains a symlink/junction.")
        for name in files:
            path = Path(directory) / name
            relative = path.relative_to(source)
            if excluded(relative) or name.endswith((".pyc", ".pyo")):
                continue
            output = inside(destination, relative.as_posix())
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, output)


def validate_source(source, skill):
    for relative in REQUIRED:
        if not (source / relative).is_file():
            raise InstallError("Incomplete Skill: missing " + relative)
    entry = (source / "SKILL.md").read_text(encoding="utf-8")
    if not re.search(r"(?m)^name:\s*[\"']?" + re.escape(skill) + r"[\"']?\s*$", entry):
        raise InstallError("SKILL.md name does not match requested Skill.")


@contextlib.contextmanager
def install_lock(target):
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = target.parent / (".kskills-" + target.name + ".lock")
    with lock.open("a+b") as handle:
        if handle.tell() == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise InstallError("Another installer is using this destination.") from None
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


def write_state(target, state):
    path = inside(target, STATE)
    temporary = inside(target, STATE + ".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=True, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def install_files(source, target, origin, adopt=False):
    new = {p.relative_to(source).as_posix(): digest(p) for p in source.rglob("*") if p.is_file()}
    old = {}
    if target.exists():
        state_path = inside(target, STATE)
        if state_path.exists():
            old = json.loads(state_path.read_text(encoding="utf-8")).get("files", {})
        elif any(target.iterdir()) and not adopt:
            raise InstallError(
                "Existing unmanaged installation. Inspect it first; --adopt-existing explicitly "
                "allows replacing source files while retaining data and .venv."
            )
    for relative, expected in old.items():
        if excluded(safe_relative(relative)):
            raise InstallError("Invalid managed file manifest.")
        path = inside(target, relative)
        if path.exists() and (not path.is_file() or digest(path) != expected):
            raise InstallError(
                "Locally modified managed file: " + relative + ". Preserve/resolve it before updating."
            )
    for relative in new:
        path = inside(target, relative)
        if path.exists() and relative not in old and not adopt:
            raise InstallError("Unmanaged file would be overwritten: " + relative)
        if path.exists() and not path.is_file():
            raise InstallError("Destination file is a directory: " + relative)
    target.mkdir(parents=True, exist_ok=True)
    # Roll back source changes on ordinary errors. Runtime/data and .venv are never renamed or backed up.
    with tempfile.TemporaryDirectory(prefix=".kskills-backup-", dir=target.parent) as temporary:
        backup = Path(temporary)
        touched = sorted(set(old) | set(new) | {STATE})
        existed = set()
        for relative in touched:
            path = inside(target, relative)
            if path.exists():
                saved = backup / relative
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, saved)
                existed.add(relative)
        try:
            for relative in new:
                output = inside(target, relative)
                output.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source / relative, output)
            for relative in old.keys() - new.keys():
                inside(target, relative).unlink(missing_ok=True)
            state = {"schema": 1, "source": origin, "files": new, "status": "FILES_INSTALLED"}
            write_state(target, state)
        except BaseException:
            for relative in touched:
                output = inside(target, relative)
                if relative in existed:
                    shutil.copy2(backup / relative, output)
                else:
                    output.unlink(missing_ok=True)
            raise
    return state


def verify_browser(target):
    python = target / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    # Offline smoke test: no external website, accounts or daemon required.
    program = """from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.set_content('<title>inbrowser installation</title><h1>Ready</h1>')
    assert page.title() == 'inbrowser installation'
    assert page.screenshot().startswith(b'\\x89PNG')
    browser.close()
"""
    subprocess.run([str(python), "-c", program], check=True, timeout=60)


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("skill", choices=["inbrowser"], nargs="?", default="inbrowser")
    group = result.add_mutually_exclusive_group()
    group.add_argument("--source-dir", type=Path, help="Local Skill directory; no Git/download required")
    group.add_argument("--archive", type=Path, help="Local repository/Skill ZIP")
    result.add_argument("--source", choices=["github", "gitee"], default="github")
    result.add_argument("--ref", default="main", help="Branch, tag or immutable commit")
    result.add_argument("--sha256", help="Expected archive SHA-256")
    result.add_argument("--destination", type=Path, help="Exact Skill directory, not its parent")
    result.add_argument("--adopt-existing", action="store_true")
    result.add_argument("--files-only", action="store_true", help="Install files only; does not report READY")
    result.add_argument("--media", action="store_true")
    result.add_argument("--skip-browser", action="store_true")
    result.add_argument(
        "--with-deps", action="store_true", help="Authorized Linux system package installation"
    )
    return result


def run(args):
    default = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "skills" / args.skill
    candidate = (args.destination or default).expanduser().absolute()
    if candidate.is_symlink() or getattr(candidate, "is_junction", lambda: False)():
        raise InstallError("Destination must not be a symlink/junction.")
    target = candidate.resolve()
    with (
        install_lock(target),
        tempfile.TemporaryDirectory(prefix=".kskills-stage-", dir=target.parent) as temporary,
    ):
        stage = Path(temporary) / args.skill
        stage.mkdir()
        local = args.source_dir
        adjacent = Path(__file__).resolve().parent / args.skill
        if (
            not local
            and not args.archive
            and not args.sha256
            and adjacent.is_dir()
            and args.ref == "main"
            and args.source == "github"
        ):
            local = adjacent
        if local:
            if args.sha256:
                raise InstallError(
                    "--sha256 verifies archives, not --source-dir. Supply an archive or omit it."
                )
            local = local.expanduser().resolve()
            if target == local or target.is_relative_to(local) or local.is_relative_to(target):
                raise InstallError(
                    "Source and installation directory must be separate, non-nested directories."
                )
            copy_source(local, stage)
            origin = {"directory": str(local)}
        else:
            archive = args.archive
            if archive:
                archive = archive.expanduser().resolve()
                checksum = digest(archive)
                if args.sha256 and checksum != args.sha256.lower():
                    raise InstallError("Source archive SHA-256 does not match.")
                origin = {"archive": str(archive), "sha256": checksum}
            else:
                ref = urllib.parse.quote(args.ref, safe="")
                url = (
                    f"https://github.com/kevin-chaos/KSkills/archive/{ref}.zip"
                    if args.source == "github"
                    else f"https://gitee.com/kevinchaos/KSkills/repository/archive/{ref}.zip"
                )
                archive = Path(temporary) / "source.zip"
                origin = {"url": url, "ref": args.ref, "sha256": download(url, archive, args.sha256)}
            unpack(archive, stage, args.skill)
        validate_source(stage, args.skill)
        # Don't stop another user's active browsing implicitly.
        runtime = target / "data/runtime/server.json"
        if runtime.exists():
            raise InstallError(
                "Runtime state exists. Stop inbrowser and resolve stale runtime state before updating."
            )
        state = install_files(stage, target, origin, args.adopt_existing)
        if not args.files_only:
            command = [sys.executable, str(target / "scripts/install.py")]
            command += [
                "--" + option.replace("_", "-")
                for option in ("media", "skip_browser", "with_deps")
                if getattr(args, option)
            ]
            try:
                subprocess.run(command, check=True)
                if not args.skip_browser:
                    verify_browser(target)
                state["status"] = "DEPENDENCIES_INSTALLED" if args.skip_browser else "READY"
            except (subprocess.SubprocessError, OSError):
                state["status"] = "DEPENDENCIES_FAILED"
                write_state(target, state)
                raise InstallError(
                    "Source installed; environment setup/verification failed. Correct the reported "
                    "dependency issue and rerun. Account data is retained."
                ) from None
            write_state(target, state)
        return {"ok": True, "status": state["status"], "destination": str(target), "source": origin}


def main():
    args = parser().parse_args()
    if sys.version_info < (3, 10):
        raise SystemExit(
            "Python 3.10+ required. Use install.ps1 or install.sh to prepare Python with consent."
        )
    try:
        print(json.dumps(run(args), ensure_ascii=True))
    except (InstallError, OSError, ValueError, zipfile.BadZipFile) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=True))
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
