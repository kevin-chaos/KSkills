import json
import os
import re
import tempfile
from pathlib import Path

from .protocol import BrowserError, require


def identifier(value):
    require(
        isinstance(value, str) and bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", value)),
        "INVALID_ID",
        "IDs must contain 1�C80 letters, digits, underscores or hyphens.",
    )
    return value


def data_home():
    explicit = os.environ.get("INBROWSER_HOME")
    if explicit:
        return Path(explicit).expanduser().resolve()
    root = Path(__file__).resolve().parents[2]
    if (root / "SKILL.md").exists():
        return root / "data"
    return Path.home() / ".inbrowser"


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, tmp = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def output_path(home, task, category, name, *, directory_output=False):
    directory = Path(home) / "tasks" / identifier(task) / category
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(
        name == Path(name).name
        and name not in ("", ".", "..")
        and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name),
        "INVALID_FILENAME",
        "Use a plain filename.",
    )
    require(
        name.split(".")[0].upper()
        not in {"CON", "PRN", "AUX", "NUL", *[f"COM{i}" for i in range(10)], *[f"LPT{i}" for i in range(10)]}
        and not name.endswith((".", " ")),
        "INVALID_FILENAME",
        "Reserved filename.",
    )
    result = directory / name
    try:
        if directory_output:
            result.mkdir(mode=0o700)
        else:
            fd = os.open(result, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
    except FileExistsError:
        raise BrowserError("FILE_EXISTS", "Output already exists; choose another filename.") from None
    return result.resolve()
