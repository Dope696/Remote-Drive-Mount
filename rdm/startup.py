"""Windows startup registration - auto-start the daemon on boot."""

import logging
import os
import sys
import winreg
from pathlib import Path
from typing import Tuple

logger = logging.getLogger(__name__)

REG_KEY = r"Software\Microsoft\Windows\Current\Run"
APP_NAME = "RemoteDriveMounter"


def _get_exe_path() -> str:
    """Return the path to the current executable (frozen) or script."""
    if getattr(sys, "frozen", False):
        return sys.executable
    return str(Path(sys.argv[0]).resolve())


def is_auto_start_enabled() -> bool:
    """Check whether the daemon is registered for Windows startup."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except FileNotFoundError:
        return False
    except OSError as e:
        logger.error("Failed to check auto-start: %s", e)
        return False


def enable_auto_start() -> Tuple[bool, str]:
    """Register the daemon for Windows startup."""
    exe = _get_exe_path()
    value = f'"{exe}" --daemon'
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY) as key:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, value)
        logger.info("Auto-start enabled: %s", value)
        return True, f"Registered: {value}"
    except OSError as e:
        logger.error("Failed to enable auto-start: %s", e)
        return False, str(e)


def disable_auto_start() -> Tuple[bool, str]:
    """Remove the daemon from Windows startup."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, APP_NAME)
        logger.info("Auto-start disabled")
        return True, "Auto-start disabled."
    except FileNotFoundError:
        return True, "Auto-start was not registered."
    except OSError as e:
        logger.error("Failed to disable auto-start: %s", e)
        return False, str(e)
