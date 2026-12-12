from __future__ import annotations

import ctypes
import os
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


# Title bar colors (Windows COLORREF = 0x00BBGGRR) matching the UI themes.
_BAR = {
    True:  {"caption": 0x00261914, "text": 0x00F8EDE8},   # dark:  bg #141926, text #e8edf8
    False: {"caption": 0x00FBF6F3, "text": 0x00493024},   # light: bg #f3f6fb, text #243049
}


def set_titlebar_theme(hwnd: int, dark: bool) -> None:
    """Make the native title bar follow the app theme.
    Win10 (1809+) and Win11: dark/light bar. Win11 only: exact caption and text colors."""
    if not hwnd:
        return
    try:
        import ctypes
        dwm = ctypes.windll.dwmapi

        def put(attr: int, value: int) -> int:
            v = ctypes.c_int(value)
            return dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attr, ctypes.byref(v), ctypes.sizeof(v))

        if put(20, 1 if dark else 0) != 0:      # DWMWA_USE_IMMERSIVE_DARK_MODE
            put(19, 1 if dark else 0)           # same flag on early Win10 builds
        put(35, _BAR[dark]["caption"])          # DWMWA_CAPTION_COLOR (Win11 only)
        put(36, _BAR[dark]["text"])             # DWMWA_TEXT_COLOR    (Win11 only)
    except Exception:
        pass


def set_window_icon(hwnd: int, ico_path: str) -> None:
    """Window / taskbar icon of the running app (replaces the Python icon in dev runs)."""
    if not hwnd or not os.path.isfile(ico_path):
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        u.LoadImageW.restype = ctypes.c_void_p
        u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
        for kind, metric in ((0, 49), (1, 11)):        # ICON_SMALL/SM_CXSMICON, ICON_BIG/SM_CXICON
            size = u.GetSystemMetrics(metric)
            handle = u.LoadImageW(None, ico_path, 1, size, size, 0x10)   # IMAGE_ICON, LR_LOADFROMFILE
            if handle:
                u.SendMessageW(ctypes.c_void_p(hwnd), 0x80, kind, ctypes.c_void_p(handle))   # WM_SETICON
    except Exception:
        pass
