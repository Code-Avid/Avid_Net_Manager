from __future__ import annotations

import json
import os
from pathlib import Path

from system_info import get_desktop_dir

ALLOWED = {
    "theme": ("light", "dark"),
    "lang": ("fa", "en"),
    "level": ("beginner", "pro"),
    "report_lang": ("fa", "en"),
}


def _file() -> Path:
    base = Path(os.environ.get("APPDATA", Path.home()))
    return base / "NetUsageAnalyzer" / "settings.json"


def defaults() -> dict:
    return {
        "theme": "light",
        "lang": "fa",
        "level": "beginner",
        "output_dir": get_desktop_dir(),
        "beginner_hours": 24,
        "beginner_count": 10,
        "pro_days": 30,
        "report_lang": "fa",
    }


def load_settings() -> dict:
    data = defaults()
    try:
        stored = json.loads(_file().read_text(encoding="utf-8"))
        if isinstance(stored, dict):
            for key in data:
                if key in stored:
                    data[key] = stored[key]
    except Exception:
        pass
    return data


def save_settings(data: dict) -> None:
    try:
        path = _file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def validate(key: str, value):
    """Return a cleaned value, or raise ValueError."""
    if key in ALLOWED:
        if value not in ALLOWED[key]:
            raise ValueError(key)
        return value
    if key == "output_dir":
        value = str(value).strip()
        if not value:
            raise ValueError(key)
        return value
    if key in ("beginner_hours", "beginner_count", "pro_days"):
        return int(value)
    raise ValueError(key)
