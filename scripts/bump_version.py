from __future__ import annotations

import argparse
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
VERSION_FILE = ROOT / "VERSION"
PYPROJECT = ROOT / "pyproject.toml"


def bump(version: str, part: str) -> str:
    major, minor, patch = [int(piece) for piece in version.strip().split(".")]
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("part", choices=["major", "minor", "patch"], nargs="?", default="patch")
    args = parser.parse_args()

    current = VERSION_FILE.read_text().strip()
    next_version = bump(current, args.part)
    VERSION_FILE.write_text(f"{next_version}\n")

    pyproject = PYPROJECT.read_text()
    pyproject = re.sub(r'(?m)^version = "[^"]+"$', f'version = "{next_version}"', pyproject)
    PYPROJECT.write_text(pyproject)
    print(next_version)


if __name__ == "__main__":
    main()
