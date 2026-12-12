from __future__ import annotations

import atexit
import csv
import re
import shutil
import subprocess
import sys
import tempfile
import time
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path, PureWindowsPath

from report_generator import write_reports
from system_info import is_admin


class AdminDenied(RuntimeError):
    """The user declined the UAC prompt."""

# SrumECmd writes SRUM timestamps in UTC. They are converted to this PC's local
# time so that "last 24 hours" and the daily buckets match the user's clock.
# If your test shows the times are already local, set this to False.
SOURCE_TIMESTAMPS_ARE_UTC = True

CACHE_SECONDS = 600          # reuse one SRUM extraction for 10 minutes (beginner mode)
MAX_HOURS = 24 * 3650
MAX_APPS = 1000


def resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base / relative


def _find_srum_tool() -> Path:
    candidates = [
        resource_path("tools/SrumECmd.exe"),
        Path(__file__).resolve().parents[1] / "tools" / "SrumECmd.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        "SrumECmd.exe was not found. Put the official SrumECmd executable and its "
        "required DLL files in the project's tools folder, then rebuild the application."
    )


# ----------------------------------------------------------------- parsing helpers
def _parse_timestamp(value: str):
    value = (value or "").strip().strip('"')
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%m/%d/%Y %H:%M:%S"):
        try:
            return datetime.strptime(value[:19], fmt)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def _to_local(ts: datetime) -> datetime:
    if not SOURCE_TIMESTAMPS_ARE_UTC:
        return ts
    try:
        return ts.replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
    except (OverflowError, OSError, ValueError):
        return ts


def _number(value):
    if value is None:
        return 0
    value = str(value).strip().replace(",", "")
    try:
        return int(float(value))
    except (ValueError, TypeError):
        return 0


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def _pick_column(headers, tokens, exclude=()):
    """First header matching the earliest token (token order = priority)."""
    for token in tokens:
        for h in headers:
            n = _norm(h)
            if token in n and not any(x in n for x in exclude):
                return h
    return None


def _row_value(row, names):
    for key in row:
        if _norm(key) in names:
            val = (row.get(key) or "").strip()
            if val:
                return val
    return ""


def _app_identity(row):
    val = _row_value(row, ("exeinfo", "applicationname", "appname", "executable"))
    if val:
        return val
    val = _row_value(row, ("exeinfodescription", "applicationdescription"))
    if val:
        return val
    # IMPORTANT: never use the CSV "Id" column here.
    val = _row_value(row, ("appid", "applicationid"))
    if val:
        return f"Unknown application (AppId: {val})"
    return "Unknown application"


def _device_map():
    """\\Device\\HarddiskVolumeN -> C: mapping, so paths show real drive letters."""
    mapping = {}
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(1024)
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            if ctypes.windll.kernel32.QueryDosDeviceW(f"{letter}:", buf, 1024):
                mapping[buf.value.lower()] = f"{letter}:"
    except Exception:
        pass
    return mapping


def _resolve_identity(identity: str, devmap: dict) -> dict:
    ident = (identity or "").strip()
    m = re.match(r"^(\\device\\harddiskvolume\d+)(\\.*)$", ident, re.I)
    if m and m.group(1).lower() in devmap:
        ident = devmap[m.group(1).lower()] + m.group(2)

    if ident.startswith("!!"):                       # SRUM short form: !!name!date!...
        parts = ident.split("!")
        name = parts[2] if len(parts) > 2 and parts[2] else ident
        if name.lower().endswith(".exe"):
            name = name[:-4]
        return {"display_name": name, "executable_path": "", "install_folder": ""}

    if re.match(r"^[A-Za-z]:\\", ident) or ident.startswith("\\"):
        p = PureWindowsPath(ident)
        name = p.stem if p.suffix.lower() == ".exe" else (p.name or ident)
        return {"display_name": name, "executable_path": ident, "install_folder": str(p.parent)}

    return {"display_name": ident, "executable_path": "", "install_folder": ""}


def _find_network_csv(folder: Path):
    matches = list(folder.glob("*NetworkUsages*Output.csv"))
    if not matches:
        matches = [p for p in folder.glob("*.csv") if "networkusage" in p.name.lower()]
    if not matches:
        raise RuntimeError(
            "SrumECmd completed but no NetworkUsages CSV was found. "
            "The installed SrumECmd version may have changed its output format."
        )
    return max(matches, key=lambda p: p.stat().st_mtime)


# ----------------------------------------------------------------- core reader
def read_usage(csv_path: Path, hours):
    """hours=None means every record SRUM still has."""
    now = datetime.now()
    cutoff = now - timedelta(hours=hours) if hours else None
    devmap = _device_map()
    apps = {}
    daily = defaultdict(lambda: {"download_bytes": 0, "upload_bytes": 0, "total_bytes": 0})
    by_interface = defaultdict(int)
    total_rows = included_rows = 0
    min_seen = max_seen = None

    with csv_path.open("r", encoding="utf-8-sig", newline="", errors="replace") as f:
        reader = csv.DictReader(f)
        schema = reader.fieldnames or []
        if not schema:
            raise RuntimeError("The NetworkUsages CSV is empty or has no header row.")

        timestamp_col = (
            _pick_column(schema, ["srutimestamp", "timestamp"], exclude=("exe",))
            or _pick_column(schema, ["time"], exclude=("exe",))
        )
        sent_col = _pick_column(schema, ["bytessent", "sentbytes", "uploadbytes", "bytesout", "outboundbytes"])
        received_col = _pick_column(schema, ["bytesreceived", "receivedbytes", "downloadbytes", "bytesin", "inboundbytes"])
        user_col = _pick_column(schema, ["username"])
        iface_col = _pick_column(schema, ["interfacetype", "networkadapter", "interface"], exclude=("luid",))
        profile_col = _pick_column(schema, ["profilename"])

        if not sent_col or not received_col:
            raise RuntimeError(
                "Could not identify upload/download byte columns in the NetworkUsages CSV.\n"
                f"Detected columns: {', '.join(schema)}\n"
                "No guessed totals were generated. Please share this CSV header for compatibility work."
            )

        for row in reader:
            total_rows += 1
            raw_ts = _parse_timestamp(row.get(timestamp_col, "")) if timestamp_col else None
            if raw_ts is None:
                continue
            ts = _to_local(raw_ts)
            min_seen = ts if min_seen is None or ts < min_seen else min_seen
            max_seen = ts if max_seen is None or ts > max_seen else max_seen
            if (cutoff and ts < cutoff) or ts > now + timedelta(days=1):
                continue

            sent = _number(row.get(sent_col))
            received = _number(row.get(received_col))
            if sent < 0 or received < 0:
                continue

            identity = _app_identity(row)
            item = apps.get(identity)
            if item is None:
                info = _resolve_identity(identity, devmap)
                item = apps[identity] = {
                    "application_name": info["display_name"],
                    "identity": identity,
                    "executable_path": info["executable_path"],
                    "install_folder": info["install_folder"],
                    "description": _row_value(row, ("exeinfodescription", "applicationdescription")),
                    "download_bytes": 0, "upload_bytes": 0, "total_bytes": 0, "record_count": 0,
                    "_days": set(), "_users": set(), "_ifaces": set(),
                    "_first": ts, "_last": ts,
                }
            item["download_bytes"] += received
            item["upload_bytes"] += sent
            item["total_bytes"] += received + sent
            item["record_count"] += 1
            item["_first"] = min(item["_first"], ts)
            item["_last"] = max(item["_last"], ts)
            day = ts.date().isoformat()
            item["_days"].add(day)
            if user_col and row.get(user_col):
                item["_users"].add(row[user_col].strip())
            iface = ""
            if iface_col and row.get(iface_col):
                iface = row[iface_col].strip()
            if profile_col and row.get(profile_col):
                iface = (iface + " / " if iface else "") + row[profile_col].strip()
            if iface:
                item["_ifaces"].add(iface)
            by_interface[iface or "?"] += received + sent

            d = daily[(day, identity)]
            d["download_bytes"] += received
            d["upload_bytes"] += sent
            d["total_bytes"] += received + sent
            included_rows += 1

    app_list = []
    for item in apps.values():
        item["active_days"] = len(item.pop("_days"))
        item["users"] = sorted(item.pop("_users"))
        item["interfaces"] = sorted(item.pop("_ifaces"))
        item["first_seen"] = item.pop("_first").isoformat(sep=" ")
        item["last_seen"] = item.pop("_last").isoformat(sep=" ")
        app_list.append(item)
    app_list.sort(key=lambda x: x["total_bytes"], reverse=True)

    daily_list = [
        {
            "date": day,
            "application_name": apps[identity]["application_name"],
            "executable_path": apps[identity]["executable_path"],
            **values,
        }
        for (day, identity), values in sorted(daily.items())
    ]
    return {
        "applications": app_list,
        "daily": daily_list,
        "by_interface": dict(sorted(by_interface.items(), key=lambda kv: kv[1], reverse=True)),
        "total_rows_in_source": total_rows,
        "included_rows": included_rows,
        "source_columns": schema,
        "source_first_timestamp": min_seen.isoformat(sep=" ") if min_seen else None,
        "source_last_timestamp": max_seen.isoformat(sep=" ") if max_seen else None,
        "cutoff": cutoff.isoformat(sep=" ") if cutoff else None,
        "generated_at": now.isoformat(sep=" "),
        "timestamps_assumed_utc": SOURCE_TIMESTAMPS_ARE_UTC,
    }


# ----------------------------------------------------------------- SrumECmd runner
def _srum_db() -> Path:
    srum = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "sru" / "SRUDB.dat"
    try:
        exists = srum.is_file()
    except PermissionError:
        # C:\Windows\System32\sru is admin-only. This normal (non-elevated) process cannot
        # even look at it; the elevated SrumECmd will report if the file is really missing.
        exists = True
    if not exists:
        raise FileNotFoundError(f"Windows SRUM database was not found:\n{srum}")
    return srum


def _run_elevated_hidden(exe: str, args, cwd: str = "", timeout: int = 600) -> int:
    """Run exe through UAC with no visible window and wait for it. Only this small
    tool is elevated; the app itself keeps running normally (no restart, no flicker)."""
    import ctypes
    from ctypes import wintypes

    class SHELLEXECUTEINFOW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
            ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR),
            ("lpParameters", wintypes.LPCWSTR), ("lpDirectory", wintypes.LPCWSTR),
            ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
            ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR),
            ("hkeyClass", wintypes.HANDLE), ("dwHotKey", wintypes.DWORD),
            ("hIconOrMonitor", wintypes.HANDLE), ("hProcess", wintypes.HANDLE),
        ]

    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(SHELLEXECUTEINFOW)]
    shell32.ShellExecuteExW.restype = wintypes.BOOL
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    info = SHELLEXECUTEINFOW()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = 0x00000040 | 0x00000100          # NOCLOSEPROCESS | NOASYNC
    info.lpVerb = "runas"
    info.lpFile = exe
    info.lpParameters = args if isinstance(args, str) else subprocess.list2cmdline(args)
    info.lpDirectory = cwd or str(Path(exe).parent)
    info.nShow = 0                                 # SW_HIDE

    ctypes.windll.ole32.CoInitializeEx(None, 2)    # worker thread needs COM for ShellExecute
    try:
        if not shell32.ShellExecuteExW(ctypes.byref(info)):
            err = ctypes.get_last_error()
            if err == 1223:                        # ERROR_CANCELLED
                raise AdminDenied("Administrator permission was not granted.")
            raise RuntimeError(f"Could not start SrumECmd with administrator rights (error {err}).")
        handle = info.hProcess
        if kernel32.WaitForSingleObject(handle, timeout * 1000) == 0x102:   # WAIT_TIMEOUT
            kernel32.TerminateProcess(handle, 1)
            kernel32.CloseHandle(handle)
            raise TimeoutError("SrumECmd took too long and was stopped.")
        code = wintypes.DWORD(1)
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        kernel32.CloseHandle(handle)
        return int(code.value)
    finally:
        ctypes.windll.ole32.CoUninitialize()


def _current_user_sid() -> str:
    try:
        out = subprocess.run(
            ["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
        sid = out.strip().split(",")[-1].strip().strip('"')
        return sid if sid.startswith("S-1-") else ""
    except Exception:
        return ""


def _run_srum_tool(raw_folder: Path, temp_folder: Path, log_file: Path, status=None) -> Path:
    status = status or (lambda _code: None)
    srum = _srum_db()
    tool = _find_srum_tool()
    # Do not pass the SOFTWARE hive with -r (it can be locked by Windows).
    args = ["-f", str(srum), "--csv", str(raw_folder), "--temp", str(temp_folder)]
    command = [str(tool), *args]

    if is_admin():
        status("extracting")
        completed = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=600,
        )
        code, out, err = completed.returncode, completed.stdout or "", completed.stderr or ""
    else:
        status("uac")
        # Files made by an elevated process may be unreadable for this normal process, so the
        # same elevated step also grants the current user access to the output folder.
        inner = subprocess.list2cmdline(command)
        sid = _current_user_sid()
        if sid:
            inner += " && " + subprocess.list2cmdline(
                ["icacls", str(raw_folder.parent), "/grant", f"*{sid}:(OI)(CI)F", "/T", "/C", "/Q"])
        code = _run_elevated_hidden("cmd.exe", f'/d /s /c "{inner}"', str(tool.parent))  # AdminDenied if declined
        status("extracting")
        out = err = "(run elevated and hidden: see the SrumECmd *_ConsoleLog.txt file in this folder's srum_raw)"

    log_file.write_text(
        "COMMAND:\n" + subprocess.list2cmdline(command)
        + "\n\nEXIT CODE:\n" + str(code)
        + "\n\nSTDOUT:\n" + out + "\n\nSTDERR:\n" + err,
        encoding="utf-8",
    )
    if code != 0:
        raise RuntimeError(f"SrumECmd failed with exit code {code}.\nSee: {log_file}")
    return srum


# ----------------------------------------------------------------- beginner mode
_CACHE = {"dir": None, "csv": None, "at": 0.0}


def _clear_cache():
    if _CACHE["dir"]:
        shutil.rmtree(_CACHE["dir"], ignore_errors=True)
    _CACHE.update(dir=None, csv=None, at=0.0)


atexit.register(_clear_cache)


def _cached_network_csv(status):
    if _CACHE["csv"] and Path(_CACHE["csv"]).is_file() and time.time() - _CACHE["at"] < CACHE_SECONDS:
        status("cached")
        return Path(_CACHE["csv"])
    _clear_cache()
    base = Path(tempfile.gettempdir()) / f"avid_{os.getpid()}_{int(time.time())}"
    raw, tmp = base / "raw", base / "tmp"
    raw.mkdir(parents=True)
    tmp.mkdir()
    _run_srum_tool(raw, tmp, base / "extraction_log.txt", status)
    csv_path = _find_network_csv(raw)
    shutil.rmtree(tmp, ignore_errors=True)
    _CACHE.update(dir=base, csv=str(csv_path), at=time.time())
    return csv_path


def run_beginner(hours: int, count: int, status_callback=None):
    if not isinstance(hours, int) or not 1 <= hours <= MAX_HOURS:
        raise ValueError("Invalid period.")
    if not isinstance(count, int) or not 1 <= count <= MAX_APPS:
        raise ValueError("Invalid application count.")
    status = status_callback or (lambda _code: None)

    csv_path = _cached_network_csv(status)
    status("processing")
    data = read_usage(csv_path, hours)
    apps = data["applications"]
    rows = [
        {
            "name": a["application_name"],
            "identity": a["identity"],
            "total_bytes": a["total_bytes"],
            "download_bytes": a["download_bytes"],
            "upload_bytes": a["upload_bytes"],
            "install_folder": a["install_folder"],
            "executable_path": a["executable_path"],
        }
        for a in apps[:count]
    ]
    return {
        "level": "beginner",
        "hours": hours,
        "count": count,
        "rows": rows,
        "apps_found": len(apps),
        "total_bytes": sum(a["total_bytes"] for a in apps),
        "available_from": data["source_first_timestamp"],
        "available_to": data["source_last_timestamp"],
    }


# ----------------------------------------------------------------- professional mode
def run_pro(days: int, output_dir: Path, lang: str = "fa", status_callback=None):
    """days=0 means every record SRUM still has."""
    if not isinstance(days, int) or not 0 <= days <= 3650:
        raise ValueError("Invalid period.")
    if lang not in ("fa", "en"):
        lang = "en"
    status = status_callback or (lambda _code: None)

    output_dir.mkdir(parents=True, exist_ok=True)
    srum = _srum_db()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_folder = output_dir / f"NetUsage_Report_{stamp}"
    raw_folder = report_folder / "srum_raw"
    temp_folder = report_folder / "srum_temp"
    raw_folder.mkdir(parents=True)
    temp_folder.mkdir()

    _run_srum_tool(raw_folder, temp_folder, report_folder / "srum_extraction_log.txt", status)
    shutil.rmtree(temp_folder, ignore_errors=True)

    status("processing")
    network_csv = _find_network_csv(raw_folder)
    data = read_usage(network_csv, days * 24 if days else None)
    data.update({
        "requested_days": days,
        "source_database": str(srum),
        "source_csv": network_csv.name,
    })

    status("writing")
    files = write_reports(report_folder, data, lang)

    totals = data["overall_totals"]
    return {
        "level": "pro",
        "folder": str(report_folder),
        "files": files,
        "requested_days": days,
        "apps_found": len(data["applications"]),
        "download_bytes": totals["download_bytes"],
        "upload_bytes": totals["upload_bytes"],
        "total_bytes": totals["total_bytes"],
        "available_from": data["source_first_timestamp"],
        "available_to": data["source_last_timestamp"],
        "range_limited": bool(days and data["source_first_timestamp"] and
                              datetime.fromisoformat(data["source_first_timestamp"]) > datetime.now() - timedelta(days=days - 1)),
    }
