"""Create a source-only Skill archive suitable for sharing or GitHub releases."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    root = Path(__file__).resolve().parents[1]
    files = [
        root / name
        for name in ("SKILL.md", "README.md", "AGENTS.md", "pyproject.toml", ".gitignore", "MANIFEST.in")
    ]
    for folder, pattern in (
        ("src/inbrowser", "*.py"),
        ("scripts", "*.py"),
        ("tests", "*.py"),
        ("references", "*.md"),
        ("agents", "*.yaml"),
    ):
        files.extend((root / folder).rglob(pattern))
    if (root / "LICENSE").exists():
        files.append(root / "LICENSE")
    archive = root / "dist" / "inbrowser-skill.zip"
    archive.parent.mkdir(exist_ok=True)
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as output:
        for path in sorted(files):
            if path.is_symlink():
                raise RuntimeError(f"Refusing symlink in source package: {path.name}")
            output.write(path, "inbrowser/" + path.relative_to(root).as_posix())
    print(archive)


if __name__ == "__main__":
    main()
