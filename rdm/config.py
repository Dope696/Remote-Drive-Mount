"""Configuration management - load and save connection profiles."""

import json
import logging
import os
from pathlib import Path
from typing import List

from .models import Profile

logger = logging.getLogger(__name__)


class ConfigManager:
    """Manages persistent storage of connection profiles."""

    def __init__(self):
        appdata = os.environ.get("APPDATA", str(Path.home()))
        self.config_dir = Path(appdata) / "RemoteDriveMounter"
        self.config_file = self.config_dir / "profiles.json"
        self.config_dir.mkdir(parents=True, exist_ok=True)

    def load_profiles(self) -> List[Profile]:
        if not self.config_file.exists():
            return []
        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            profiles = [Profile.from_dict(item) for item in data]
            logger.info("Loaded %d profiles from %s", len(profiles), self.config_file)
            return profiles
        except (json.JSONDecodeError, TypeError, ValueError) as e:
            logger.error("Failed to load profiles: %s", e)
            return []

    def save_profiles(self, profiles: List[Profile]) -> None:
        data = [p.to_dict() for p in profiles]
        try:
            with open(self.config_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            logger.info("Saved %d profiles to %s", len(profiles), self.config_file)
        except OSError as e:
            logger.error("Failed to save profiles: %s", e)
