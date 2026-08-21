"""Application settings: model + JSON persistence (no Qt dependency)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from workbench.core.logger import get_logger

DEFAULT_SETTINGS_PATH = Path.home() / ".sd_workbench" / "settings.json"


@dataclass
class AppSettings:
    """Mutable settings. Fields are added here as the settings UI grows."""

    show_offline_button: bool = True
    error_log_mode: bool = False
    cache_max_gb: int = 2


class SettingsStore:
    """Loads/saves :class:`AppSettings` to a JSON file, tolerating missing/corrupt data."""

    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_SETTINGS_PATH

    @property
    def path(self) -> Path:
        return self._path

    def load(self) -> AppSettings:
        if not self._path.exists():
            return AppSettings()
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            get_logger().info(f"设置文件读取失败，使用默认设置: {exc}")
            return AppSettings()
        if not isinstance(raw, dict):
            return AppSettings()
        known = {field.name for field in fields(AppSettings)}
        return AppSettings(**{key: value for key, value in raw.items() if key in known})

    def save(self, settings: AppSettings) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(asdict(settings), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
