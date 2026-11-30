"""Build the self-contained MediaTeleBot installation ZIP for GitHub Releases."""
import argparse
import json
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from google_calendar import SHARED_CLIENT_FILENAME, parse_desktop_client
from install_core import FILES
from updater import CURRENT_VERSION


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-shared-oauth", action="store_true")
    args = parser.parse_args()
    shared = os.environ.get("GOOGLE_OAUTH_DESKTOP_JSON", "").strip()
    if not shared and args.require_shared_oauth:
        parser.error("Thiếu cấu hình OAuth Desktop chung cho bản phát hành.")
    client = parse_desktop_client(shared) if shared else None
    source = Path(__file__).resolve().parent
    dist = source / "dist"
    dist.mkdir(exist_ok=True)
    name = f"MediaTeleBot-{CURRENT_VERSION}"
    archive = dist / f"{name}.zip"
    scripts = ("CaiDat.command", "CapNhat-Mac.command", "CaiDat-Windows.cmd")
    with ZipFile(archive, "w", ZIP_DEFLATED) as package:
        for file in (*FILES, *scripts, "README.md", "config.example.json"):
            package.write(source / file, f"{name}/{file}")
        if client:
            document = {"installed": {"client_id": client["id"], "client_secret": client["secret"]}}
            package.writestr(f"{name}/{SHARED_CLIENT_FILENAME}", json.dumps(document), compress_type=ZIP_DEFLATED)
    with ZipFile(archive) as package:
        if bad_file := package.testzip():
            raise ValueError(f"Invalid ZIP entry: {bad_file}")
    print(archive)


if __name__ == "__main__":
    main()
