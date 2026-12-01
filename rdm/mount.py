"""Rclone wrapper - generates configs, starts mounts, tests connections."""

import ctypes
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Optional, Tuple

from .models import Profile, PROTOCOL_SFTP

logger = logging.getLogger(__name__)

_CREATION_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _bundled_path(filename: str) -> Optional[str]:
    """Return the path to a file bundled by PyInstaller or located in bin/.

    Checks (in order):
      1. PyInstaller temp dir (sys._MEIPASS) when frozen
      2. bin/ directory next to the package source
      3. bin/ directory next to the executable/script
    """
    candidates = []

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / filename)

    package_dir = Path(__file__).resolve().parent.parent
    candidates.append(package_dir / "bin" / filename)

    candidates.append(Path(sys.argv[0]).resolve().parent / "bin" / filename)

    for c in candidates:
        if c.is_file():
            logger.debug("Found bundled file: %s", c)
            return str(c)

    return None


class MountInfo:
    """Tracks a single active mount and its resources."""

    def __init__(
        self,
        profile_name: str,
        drive_letter: str,
        config_path: str,
        log_path: str,
        log_file,
        process: subprocess.Popen,
    ):
        self.profile_name = profile_name
        self.drive_letter = drive_letter
        self.config_path = config_path
        self.log_path = log_path
        self.log_file = log_file
        self.process = process

    def is_alive(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def get_errors(self) -> str:
        """Read the rclone log output."""
        try:
            if self.log_file:
                self.log_file.flush()
            with open(self.log_path, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        except Exception:
            return ""

    def terminate(self) -> None:
        """Stop the mount process and clean up temporary files."""
        if self.process:
            try:
                self.process.terminate()
                self.process.wait(timeout=10)
            except Exception:
                try:
                    self.process.kill()
                    self.process.wait(timeout=5)
                except Exception:
                    pass
        if self.log_file:
            try:
                self.log_file.close()
            except Exception:
                pass
        for path in (self.config_path, self.log_path):
            if path:
                try:
                    os.unlink(path)
                except OSError:
                    pass


def find_rclone() -> Optional[str]:
    """Locate the rclone executable: bundled first, then system PATH."""
    bundled = _bundled_path("rclone.exe")
    if bundled:
        return bundled
    return shutil.which("rclone")


def check_winfsp() -> bool:
    """Check whether WinFsp appears to be installed."""
    for env_var in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(env_var)
        if base and (Path(base) / "WinFsp").exists():
            return True
    return False


def get_winfsp_installer_path() -> Optional[str]:
    """Return the path to the bundled WinFsp MSI installer, if available."""
    for name in ("winfsp-installer.msi",):
        path = _bundled_path(name)
        if path:
            return path
    return None


def install_winfsp(installer_path: str) -> Tuple[bool, str]:
    """Launch the WinFsp MSI installer with admin elevation.

    Returns (success, message).
    """
    try:
        SW_SHOWNORMAL = 1
        result = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            "msiexec.exe",
            f'/i "{installer_path}" /passive',
            None,
            SW_SHOWNORMAL,
        )
        if result <= 32:
            return False, f"Installer failed (error code {result})."
        return True, "WinFsp installer launched. Please wait for it to complete."
    except Exception as e:
        return False, str(e)


def _safe_section_name(name: str) -> str:
    """Sanitize a profile name for use as an rclone config section."""
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
    return safe or "remote"


def _obscure_password(rclone_path: str, password: str) -> str:
    """Use rclone to obscure a password for the config file."""
    if not password:
        return ""
    try:
        result = subprocess.run(
            [rclone_path, "obscure", password],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=_CREATION_FLAGS,
        )
        if result.returncode == 0:
            return result.stdout.strip()
    except Exception:
        pass
    return password


def generate_config(profile: Profile, rclone_path: str) -> Tuple[str, str]:
    """Create a temporary rclone config file for the profile.

    Returns (config_path, section_name).
    """
    section = _safe_section_name(profile.name)
    lines = [
        f"[{section}]",
        f"type = {profile.protocol}",
        f"host = {profile.host}",
        f"user = {profile.username}",
    ]
    if profile.password:
        lines.append(f"pass = {_obscure_password(rclone_path, profile.password)}")
    port = profile.port if profile.port else profile.default_port()
    lines.append(f"port = {port}")
    if profile.protocol == PROTOCOL_SFTP and profile.key_file:
        lines.append(f"key_file = {profile.key_file}")
    content = "\n".join(lines) + "\n"

    fd, config_path = tempfile.mkstemp(suffix=".conf", prefix="rdm_")
    with os.fdopen(fd, "w") as f:
        f.write(content)
    return config_path, section


def test_connection(
    rclone_path: str, config_path: str, section: str, remote_path: str
) -> Tuple[bool, str]:
    """Test a connection by listing directories on the remote."""
    remote = f"{section}:"
    if remote_path:
        remote += remote_path
    try:
        result = subprocess.run(
            [rclone_path, "lsd", remote, "--config", config_path],
            capture_output=True,
            text=True,
            timeout=30,
            creationflags=_CREATION_FLAGS,
        )
        if result.returncode == 0:
            dirs = result.stdout.strip()
            if dirs:
                return True, "Connection successful.\n\nDirectories:\n" + dirs
            return True, "Connection successful (empty remote)."
        return False, result.stderr.strip() or "Connection failed."
    except subprocess.TimeoutExpired:
        return False, "Connection timed out (30s)."
    except Exception as e:
        return False, str(e)


def start_mount(
    rclone_path: str, config_path: str, section: str, profile: Profile
) -> MountInfo:
    """Start an rclone mount process. Returns a MountInfo tracker."""
    remote = f"{section}:"
    if profile.remote_path:
        remote += profile.remote_path
    drive = f"{profile.drive_letter}:/"

    cmd = [
        rclone_path,
        "mount",
        remote,
        drive,
        "--config",
        config_path,
        "--vfs-cache-mode",
        "full",
        "--network-mode",
        "--volname",
        profile.name,
        "--file-perms",
        "0777",
        "--dir-perms",
        "0777",
        "--log-level",
        "INFO",
        "--transfers",
        "4",
        "--checkers",
        "8",
        "--timeout",
        "5m",
        "--contimeout",
        "30s",
    ]

    log_fd, log_path = tempfile.mkstemp(suffix=".log", prefix="rdm_mount_")
    log_file = os.fdopen(log_fd, "w")

    process = subprocess.Popen(
        cmd,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        creationflags=_CREATION_FLAGS,
    )

    return MountInfo(
        profile_name=profile.name,
        drive_letter=profile.drive_letter,
        config_path=config_path,
        log_path=log_path,
        log_file=log_file,
        process=process,
    )


def start_mount_and_check(
    rclone_path: str,
    config_path: str,
    section: str,
    profile: Profile,
    wait_seconds: float = 3.0,
) -> Tuple[Optional[MountInfo], str]:
    """Start a mount and wait briefly to check if it stays alive.

    Returns (mount_info, error_message). On success, error_message is "".
    """
    mount_info = start_mount(rclone_path, config_path, section, profile)
    time.sleep(wait_seconds)

    if mount_info.is_alive():
        return mount_info, ""

    errors = mount_info.get_errors()
    mount_info.terminate()
    if not errors:
        errors = "rclone exited immediately. Check that WinFsp is installed and the drive letter is available."
    return None, errors


def available_drive_letters() -> list:
    """Return a list of drive letters that are not currently in use."""
    import string

    used = set()
    for c in string.ascii_uppercase:
        if os.path.exists(f"{c}:\\"):
            used.add(c)
    return [c for c in string.ascii_uppercase if c not in used]
