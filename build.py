#!/usr/bin/env python3
"""Build script: download rclone + WinFsp, then bundle into a standalone exe.

Usage:
    python build.py
"""

import io
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
import json
from pathlib import Path

BIN_DIR = Path(__file__).resolve().parent / "bin"
APP_NAME = "RemoteDriveMounter"


def download(url: str, dest: Path):
    print(f"  Downloading {url} ...")
    with urllib.request.urlopen(url) as resp, open(dest, "wb") as out:
        shutil.copyfileobj(resp, out)
    print(f"  Saved -> {dest} ({dest.stat().st_size // 1024} KB)")


def setup_rclone():
    rclone_exe = BIN_DIR / "rclone.exe"
    if rclone_exe.exists():
        print("[+] rclone.exe already present, skipping download.")
        return

    print("[*] Downloading rclone...")
    url = "https://downloads.rclone.org/rclone-current-windows-amd64.zip"
    tmp_zip = BIN_DIR / "rclone.zip"
    download(url, tmp_zip)

    print("  Extracting...")
    with zipfile.ZipFile(tmp_zip) as zf:
        for name in zf.namelist():
            if name.endswith("rclone.exe"):
                with zf.open(name) as src, open(rclone_exe, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                break
    tmp_zip.unlink()
    print(f"  rclone.exe ready ({rclone_exe.stat().st_size // (1024*1024)} MB)")


def setup_winfsp():
    msi = BIN_DIR / "winfsp-installer.msi"
    if msi.exists():
        print("[+] winfsp-installer.msi already present, skipping download.")
        return

    print("[*] Downloading WinFsp installer...")
    api_url = "https://api.github.com/repos/winfsp/winfsp/releases/latest"
    with urllib.request.urlopen(api_url) as resp:
        release = json.load(resp)

    msi_url = None
    for asset in release.get("assets", []):
        if asset["name"].endswith(".msi"):
            msi_url = asset["browser_download_url"]
            break

    if not msi_url:
        print("  ERROR: Could not find WinFsp MSI download URL.")
        sys.exit(1)

    download(msi_url, msi)
    print(f"  winfsp-installer.msi ready ({msi.stat().st_size // 1024} KB)")


def run_pyinstaller():
    print("[*] Building executable with PyInstaller...")
    sep = ";" if os.name == "nt" else ":"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconsole",
        "--onefile",
        "--name", APP_NAME,
        "--collect-all", "rdm",
        "--add-binary", f"{BIN_DIR / 'rclone.exe'}{sep}.",
        "--add-data", f"{BIN_DIR / 'winfsp-installer.msi'}{sep}.",
        "main.py",
    ]
    print(f"  Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)
    print(f"\n[+] Build complete: dist{os.sep}{APP_NAME}.exe")


def main():
    BIN_DIR.mkdir(parents=True, exist_ok=True)

    setup_rclone()
    setup_winfsp()
    run_pyinstaller()

    exe = Path("dist") / f"{APP_NAME}.exe"
    print(f"\n[+] Standalone executable: {exe} ({exe.stat().st_size // (1024*1024)} MB)")
    print("[+] No external dependencies needed except WinFsp (bundled installer).")


if __name__ == "__main__":
    main()
