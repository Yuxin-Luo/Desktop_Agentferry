from __future__ import annotations
import json
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import List, Optional


@dataclass
class CodeCli:
    base_url: str = "https://api.anthropic.com"
    api_key: str = ""
    model: str = "claude-sonnet-5"


@dataclass
class ChatApi:
    base_url: str = "https://api.anthropic.com"
    api_key: str = ""
    model: str = "claude-haiku-4-5-20251001"


@dataclass
class SafeZone:
    name: str
    path: str
    default: bool = False

    def is_relative_to_zone(self, p: Path) -> bool:
        """Check if path p is inside this safe zone (blocks traversal attacks)."""
        try:
            return Path(p).resolve().is_relative_to(Path(self.path).resolve())
        except (OSError, ValueError):
            return False


@dataclass
class AppSettings:
    code_cli: CodeCli = field(default_factory=CodeCli)
    chat_api: ChatApi = field(default_factory=ChatApi)
    safe_zones: List[SafeZone] = field(default_factory=list)


def load_settings(path: Path) -> AppSettings:
    if not path.exists():
        return AppSettings()
    data = json.loads(path.read_text())
    return AppSettings(
        code_cli=CodeCli(**data.get("code_cli", {})),
        chat_api=ChatApi(**data.get("chat_api", {})),
        safe_zones=[SafeZone(**z) for z in data.get("safe_zones", [])],
    )


def save_settings(app: AppSettings, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(asdict(app), indent=2))
