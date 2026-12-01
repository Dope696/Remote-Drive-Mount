#!/usr/bin/env python3
"""Remote Drive Mounter - entry point.

Mount SFTP/FTP connections as Windows drive letters.
Requires rclone (https://rclone.org) and WinFsp (https://winfsp.dev).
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
    logger.info("Starting Remote Drive Mounter")

    try:
        from rdm.app import Application

        app = Application()
        app.run()
    except Exception:
        logger.exception("Fatal error")
        raise


if __name__ == "__main__":
    main()
