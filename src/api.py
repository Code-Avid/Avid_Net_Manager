from __future__ import annotations

import json
import os
import threading
import webbrowser
from pathlib import Path

import webview

from analyzer import resource_path, AdminDenied, run_beginner, run_pro, MAX_HOURS, MAX_APPS
from report_generator import write_table_csv
from settings import load_settings, save_settings, validate
from system_info import get_windows_version, is_admin, set_titlebar_theme, set_window_icon


class Api:
    """Methods of this class are callable from JavaScript: pywebview.api.<name>()."""

    def __init__(self, pending=None):
        self._window = None
        self._busy = False
        self._pending = pending
        self._settings = load_settings()
        self._last_rows = []

    def bind(self, window):
        self._window = window

    # ---- bootstrap / settings -------------------------------------------------
    def get_bootstrap(self):
        pending, self._pending = self._pending, None
        return {
            "settings": self._settings,
            "pending": pending,
            "system": get_windows_version(),
            "admin": is_admin(),
        }

    def set_setting(self, key, value):
        try:
            self._settings[key] = validate(key, value)
        except (ValueError, TypeError):
            return False
        save_settings(self._settings)
        return True

    # ---- native title bar follows the theme ------------------------------------
    def _hwnd(self):
        try:
            return int(self._window.native.Handle.ToInt64())
        except Exception:
            try:
                import ctypes
                return int(ctypes.windll.user32.FindWindowW(None, self._window.title) or 0)
            except Exception:
                return 0

    def set_titlebar(self, dark):
        hwnd = self._hwnd()
        set_titlebar_theme(hwnd, bool(dark))
        set_window_icon(hwnd, str(resource_path("assets/app.ico")))
        return True

    # ---- folders ---------------------------------------------------------------
    def choose_folder(self):
        kind = webview.FileDialog.FOLDER if hasattr(webview, "FileDialog") else webview.FOLDER_DIALOG
        result = self._window.create_file_dialog(kind, directory=self._settings["output_dir"])
        if result:
            path = result[0] if isinstance(result, (list, tuple)) else result
            self.set_setting("output_dir", path)
            return path
        return None

    def open_url(self, url):
        url = str(url)
        if url.startswith(("https://", "http://")):
            webbrowser.open(url)
            return True
        return False

    def open_folder(self, path):
        p = Path(str(path))
        if p.is_dir():
            os.startfile(str(p))
            return True
        return False

    # ---- analysis --------------------------------------------------------------
    def _clean(self, req):
        level = req.get("level")
        if level == "beginner":
            hours, count = int(req["hours"]), int(req["count"])
            if not 1 <= hours <= MAX_HOURS or not 1 <= count <= MAX_APPS:
                raise ValueError("range")
            return {"level": level, "hours": hours, "count": count}
        if level == "pro":
            days = int(req["days"])
            if not 0 <= days <= 3650:
                raise ValueError("range")
            lang = req.get("report_lang", "fa")
            return {"level": level, "days": days, "report_lang": lang if lang in ("fa", "en") else "fa"}
        raise ValueError("level")

    def start_analysis(self, request):
        if self._busy:
            return {"ok": False, "error": "busy"}
        try:
            req = self._clean(request)
        except (ValueError, KeyError, TypeError):
            return {"ok": False, "error": "invalid"}

        # remember the choices
        for key, value in (
            ("level", req["level"]),
            ("beginner_hours", req.get("hours")),
            ("beginner_count", req.get("count")),
            ("pro_days", req.get("days")),
            ("report_lang", req.get("report_lang")),
        ):
            if value is not None:
                self._settings[key] = value
        save_settings(self._settings)

        self._busy = True
        threading.Thread(target=self._worker, args=(req,), daemon=True).start()
        return {"ok": True}

    def _worker(self, req):
        try:
            if req["level"] == "beginner":
                result = run_beginner(req["hours"], req["count"], self._progress)
                self._last_rows = result["rows"]
            else:
                result = run_pro(req["days"], Path(self._settings["output_dir"]),
                                 req["report_lang"], self._progress)
            self._push("onDone", result)
        except AdminDenied:
            self._push("onFail", "__admin_denied__")
        except Exception as exc:  # shown to the user in the UI
            self._push("onFail", str(exc))
        finally:
            self._busy = False

    def save_last_table(self):
        if not self._last_rows:
            return {"ok": False}
        try:
            path = write_table_csv(Path(self._settings["output_dir"]), self._last_rows,
                                   self._settings.get("lang", "fa"))
            return {"ok": True, "path": str(path), "folder": str(path.parent)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    # ---- helpers ----------------------------------------------------------------
    def _progress(self, code):
        self._push("onProgress", code)

    def _push(self, fn, payload):
        try:
            self._window.evaluate_js(f"window.{fn}({json.dumps(payload)})")
        except Exception:
            pass
