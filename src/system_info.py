from __future__ import annotations

import ctypes
import platform
from pathlib import Path


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def get_windows_version() -> str:
    version = platform.version()  # e.g. 10.0.22631
    try:
        build = int(version.split(".")[2])
        name = "Windows 11" if build >= 22000 else "Windows 10"
        return f"{name} (build {build})"
    except Exception:
        return f"Windows {version}"


def get_desktop_dir() -> str:
    """Real Desktop folder (also correct when OneDrive redirects it)."""
    try:
        buf = ctypes.create_unicode_buffer(260)
        # CSIDL_DESKTOPDIRECTORY = 0x10
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and buf.value:
            return buf.value
    except Exception:
        pass
    return str(Path.home() / "Desktop")
