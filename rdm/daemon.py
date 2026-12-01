"""Background daemon - auto-mounts profiles and keeps them alive."""

import atexit
import logging
import os
import signal
import sys
import time
from pathlib import Path
from typing import Dict, List

from .config import ConfigManager
from .models import Profile
from .mount import MountInfo, find_rclone, generate_config, start_mount_and_check

logger = logging.getLogger(__name__)

PID_FILE = Path(os.environ.get("APPDATA", str(Path.home()))) / "RemoteDriveMounter" / "daemon.pid"
RESTART_DELAY = 10
CHECK_INTERVAL = 15


def is_daemon_running() -> bool:
    """Check whether the daemon is already running via a PID file."""
    if not PID_FILE.exists():
        return False
    try:
        pid = int(PID_FILE.read_text().strip())
        import ctypes
        kernel32 = ctypes.windll.kernel32
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            PID_FILE.unlink(missing_ok=True)
            return False
        exit_code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
        kernel32.CloseHandle(handle)
        if exit_code.value == STILL_ACTIVE:
            return True
        PID_FILE.unlink(missing_ok=True)
        return False
    except Exception:
        PID_FILE.unlink(missing_ok=True)
        return False


def _write_pid():
    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    PID_FILE.write_text(str(os.getpid()))


def _clear_pid():
    PID_FILE.unlink(missing_ok=True)


class Daemon:
    """Manages mounts in the background, restarting them if they crash."""

    def __init__(self):
        self.config_mgr = ConfigManager()
        self.rclone_path = find_rclone()
        self.mounts: Dict[str, MountInfo] = {}
        self.config_paths: Dict[str, str] = {}
        self._stop = False

    def run(self):
        if not self.rclone_path:
            logger.error("Daemon: rclone not found, exiting")
            return

        logger.info("Daemon starting (PID %d)", os.getpid())
        _write_pid()
        atexit.register(_clear_pid)

        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

        self._mount_auto_profiles()

        while not self._stop:
            time.sleep(CHECK_INTERVAL)
            self._check_mounts()

        self._unmount_all()
        _clear_pid()
        logger.info("Daemon stopped")

    def _mount_auto_profiles(self):
        profiles = self.config_mgr.load_profiles()
        auto = [p for p in profiles if p.auto_mount]
        logger.info("Daemon: %d profile(s) flagged for auto-mount", len(auto))
        for p in auto:
            self._mount_profile(p)

    def _mount_profile(self, profile: Profile):
        if profile.name in self.mounts and self.mounts[profile.name].is_alive():
            return

        logger.info("Daemon: mounting '%s' -> %s:", profile.name, profile.drive_letter)
        try:
            config_path, section = generate_config(profile, self.rclone_path)
            mount_info, error = start_mount_and_check(
                self.rclone_path, config_path, section, profile
            )
            if mount_info:
                self.mounts[profile.name] = mount_info
                self.config_paths[profile.name] = config_path
                logger.info("Daemon: mounted '%s' successfully", profile.name)
            else:
                logger.error("Daemon: failed to mount '%s': %s", profile.name, error)
                try:
                    os.unlink(config_path)
                except OSError:
                    pass
        except Exception as e:
            logger.error("Daemon: exception mounting '%s': %s", profile.name, e)

    def _check_mounts(self):
        profiles = self.config_mgr.load_profiles()

        for name, mount_info in list(self.mounts.items()):
            if not mount_info.is_alive():
                logger.warning("Daemon: mount '%s' died, restarting in %ds...", name, RESTART_DELAY)
                mount_info.terminate()
                self.mounts.pop(name, None)
                cfg = self.config_paths.pop(name, None)
                if cfg:
                    try:
                        os.unlink(cfg)
                    except OSError:
                        pass

                profile = next((p for p in profiles if p.name == name), None)
                if profile:
                    time.sleep(RESTART_DELAY)
                    self._mount_profile(profile)

    def _unmount_all(self):
        for name, mount_info in list(self.mounts.items()):
            logger.info("Daemon: unmounting '%s'", name)
            mount_info.terminate()
        self.mounts.clear()
        for cfg in self.config_paths.values():
            try:
                os.unlink(cfg)
            except OSError:
                pass
        self.config_paths.clear()

    def _signal_handler(self, signum, frame):
        logger.info("Daemon: received signal %d, shutting down", signum)
        self._stop = True
