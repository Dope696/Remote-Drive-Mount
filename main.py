#!/usr/bin/env python3
"""Remote Drive Mounter - entry point.

Mount SFTP/FTP connections as Windows drive letters.
Requires rclone (https://rclone.org) and WinFsp (https://winfsp.dev).

Usage:
    RemoteDriveMounter.exe              # Launch GUI
    RemoteDriveMounter.exe --daemon     # Run as background daemon (auto-mount)
"""

import logging
import os
import sys
from pathlib import Path


def _setup_logging():
    appdata = os.environ.get("APPDATA", str(Path.home()))
    log_dir = Path(appdata) / "RemoteDriveMounter"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(log_dir / "rdm.log"),
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def main():
    _setup_logging()
    logger = logging.getLogger(__name__)

    if "--daemon" in sys.argv:
        logger.info("Starting Remote Drive Mounter in daemon mode")
        try:
            from rdm.daemon import Daemon, is_daemon_running

            if is_daemon_running():
                logger.info("Daemon already running, exiting")
                return

            daemon = Daemon()
            daemon.run()
        except Exception:
            logger.exception("Fatal error in daemon")
        return

    logger.info("Starting Remote Drive Mounter GUI")
    try:
        from rdm.app import Application

        app = Application()
        app.run()
    except Exception:
        logger.exception("Fatal error")
        raise


if __name__ == "__main__":
    main()
