"""Build the self-contained MediaTeleBot installation ZIP for GitHub Releases."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from install_core import FILES
from updater import CURRENT_VERSION


def main() -> None:
    source = Path(__file__).resolve().parent
    dist = source / "dist"
    dist.mkdir(exist_ok=True)
    name = f"MediaTeleBot-{CURRENT_VERSION}"
    archive = dist / f"{name}.zip"
    scripts = ("CaiDat.command", "CapNhat-Mac.command", "CaiDat-Windows.cmd")
    with ZipFile(archive, "w", ZIP_DEFLATED) as package:
        for file in (*FILES, *scripts, "README.md", "config.example.json"):
            package.write(source / file, f"{name}/{file}")
    with ZipFile(archive) as package:
        if bad_file := package.testzip():
            raise ValueError(f"Invalid ZIP entry: {bad_file}")
    print(archive)


if __name__ == "__main__":
    main()
