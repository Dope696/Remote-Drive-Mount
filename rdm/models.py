"""Data models for connection profiles."""

from dataclasses import dataclass, asdict, fields
from typing import Dict, Any

PROTOCOL_SFTP = "sftp"
PROTOCOL_FTP = "ftp"


@dataclass
class Profile:
    """A saved connection profile for an SFTP or FTP server."""

    name: str = ""
    protocol: str = PROTOCOL_SFTP
    host: str = ""
    port: int = 0
    username: str = ""
    password: str = ""
    key_file: str = ""
    remote_path: str = ""
    drive_letter: str = "Z"
    auto_mount: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Profile":
        valid_keys = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in valid_keys})

    def default_port(self) -> int:
        return 22 if self.protocol == PROTOCOL_SFTP else 21

    def display_port(self) -> str:
        return str(self.port) if self.port else str(self.default_port())
