from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

UNITS = {
    "fa": ["بایت", "کیلوبایت", "مگابایت", "گیگابایت", "ترابایت"],
    "en": ["B", "KB", "MB", "GB", "TB"],
}


def human_bytes(value, lang="en"):
    units = UNITS.get(lang, UNITS["en"])
    value = float(value or 0)
    for i, unit in enumerate(units):
        if value < 1024 or i == len(units) - 1:
            return f"{value:,.2f} {unit}"
        value /= 1024


TXT = {
    "fa": {
        "title": "آوید منیجر - گزارش مصرف اینترنت (مناسب تحلیل با هوش مصنوعی)",
        "generated": "زمان ساخت گزارش",
        "period_days": "بازه درخواستی: {n} روز گذشته",
        "period_all": "بازه درخواستی: تمام داده‌های موجود در SRUM",
        "filter_start": "شروع فیلتر (ساعت محلی سیستم)",
        "source_range": "بازه زمانی داده‌های منبع",
        "scanned": "تعداد رکوردهای بررسی‌شده",
        "included": "رکوردهای داخل بازه",
        "totals": "جمع کل",
        "download": "دانلود", "upload": "آپلود", "total": "مجموع",
        "ranking": "رتبه‌بندی برنامه‌ها (بیشترین مصرف اول)",
        "none": "در بازه انتخابی هیچ رکوردی پیدا نشد.",
        "path": "مسیر فایل اجرایی", "folder": "محل نصب", "desc": "توضیح",
        "users": "کاربران", "ifaces": "نوع اتصال", "active": "تعداد روزهای فعال",
        "share": "سهم از کل", "records": "تعداد رکورد",
        "first": "اولین مشاهده", "last": "آخرین مشاهده",
        "busiest": "پرمصرف‌ترین روزها", "by_iface": "مصرف بر اساس نوع اتصال",
        "limits": "محدودیت‌های داده", "cols": "ستون‌های فایل منبع",
        "companions": "فایل‌های همراه (قابل پردازش توسط ماشین)",
        "raw": "فایل‌های اصلی استخراج SRUM در پوشه srum_raw نگهداری شده‌اند.",
        "unknown": "نامشخص", "bytes": "بایت",
    },
    "en": {
        "title": "AVID MANAGER - AI INTERNET USAGE REPORT",
        "generated": "Generated at",
        "period_days": "Requested period: last {n} days",
        "period_all": "Requested period: all data available in SRUM",
        "filter_start": "Filter start (system local time)",
        "source_range": "Source timestamp range",
        "scanned": "Source records scanned",
        "included": "Records included in period",
        "totals": "OVERALL TOTALS",
        "download": "Download", "upload": "Upload", "total": "Total",
        "ranking": "APPLICATION RANKING (highest total usage first)",
        "none": "No application usage records were found inside the selected period.",
        "path": "Executable path", "folder": "Install folder", "desc": "Description",
        "users": "Users", "ifaces": "Connection type", "active": "Active days",
        "share": "Share of total", "records": "Records",
        "first": "First seen", "last": "Last seen",
        "busiest": "BUSIEST DAYS", "by_iface": "USAGE BY CONNECTION TYPE",
        "limits": "DATA LIMITATIONS", "cols": "SOURCE CSV COLUMNS",
        "companions": "Machine-readable companion files",
        "raw": "Original SRUM extraction files are retained in the srum_raw folder.",
        "unknown": "unknown", "bytes": "bytes",
    },
}

COLS = {
    "fa": {
        "application_name": "نام برنامه", "executable_path": "مسیر فایل اجرایی",
        "install_folder": "محل نصب", "description": "توضیح", "users": "کاربران",
        "interfaces": "نوع اتصال", "download_bytes": "دانلود (بایت)",
        "upload_bytes": "آپلود (بایت)", "total_bytes": "مجموع (بایت)",
        "total_human": "مجموع (خوانا)", "share_percent": "سهم از کل (درصد)",
        "active_days": "روزهای فعال", "record_count": "تعداد رکورد",
        "first_seen": "اولین مشاهده", "last_seen": "آخرین مشاهده", "date": "تاریخ",
        "rank": "رتبه",
    },
    "en": {
        "application_name": "application_name", "executable_path": "executable_path",
        "install_folder": "install_folder", "description": "description", "users": "users",
        "interfaces": "interfaces", "download_bytes": "download_bytes",
        "upload_bytes": "upload_bytes", "total_bytes": "total_bytes",
        "total_human": "total_human", "share_percent": "share_percent",
        "active_days": "active_days", "record_count": "record_count",
        "first_seen": "first_seen", "last_seen": "last_seen", "date": "date",
        "rank": "rank",
    },
}


def notes(lang: str, utc: bool):
    if lang == "fa":
        out = [
            "SRUM یک منبع تلمتری تاریخی است که خود ویندوز نگه می‌دارد و ممکن است تمام بایت‌های ترافیک شبکه را شامل نشود.",
            "فقط رکوردهایی که زمانشان داخل بازه انتخابی است در گزارش آمده‌اند.",
            "نام و مسیر برنامه‌ها از فیلدهای ExeInfo در SRUM گرفته شده و ممکن است ناقص باشد "
            "(برای سرویس‌ها و برنامه‌های فروشگاهی مسیر نصب معمولاً خالی است).",
            "ویندوز معمولاً فقط حدود ۳۰ روز داده SRUM نگه می‌دارد؛ بازه‌های طولانی‌تر فقط تا جایی پر می‌شوند که داده وجود دارد.",
        ]
        if utc:
            out.append("زمان رکوردها از UTC به ساعت محلی همین سیستم تبدیل شده است.")
    else:
        out = [
            "SRUM is a Windows-maintained historical telemetry source; it may not contain every byte of network traffic.",
            "The report includes only records with timestamps inside the selected time window.",
            "Application names and paths come from SRUM ExeInfo fields and may be incomplete "
            "(services and Store apps usually have no install path).",
            "Windows usually keeps only about 30 days of SRUM data; longer periods are filled only as far as data exists.",
        ]
        if utc:
            out.append("Record times were converted from UTC to this computer's local time.")
    return out


def _unit_txt(n, lang):
    return f"{n:,} {TXT[lang]['bytes']} ({human_bytes(n, lang)})"


def write_reports(folder: Path, data: dict, lang: str = "en"):
    lang = lang if lang in TXT else "en"
    T, C = TXT[lang], COLS[lang]
    apps, daily = data["applications"], data["daily"]

    totals = {
        "download_bytes": sum(x["download_bytes"] for x in apps),
        "upload_bytes": sum(x["upload_bytes"] for x in apps),
        "total_bytes": sum(x["total_bytes"] for x in apps),
    }
    data["overall_totals"] = totals
    data["overall_totals_human"] = {k: human_bytes(v, "en") for k, v in totals.items()}
    grand = totals["total_bytes"] or 1
    for a in apps:
        a["share_percent"] = round(a["total_bytes"] * 100 / grand, 2)
    data["report_language"] = lang
    data["notes"] = notes(lang, data.get("timestamps_assumed_utc", False))

    by_day = defaultdict(int)
    for row in daily:
        by_day[row["date"]] += row["total_bytes"]
    busiest = sorted(by_day.items(), key=lambda kv: kv[1], reverse=True)[:5]
    data["busiest_days"] = [{"date": d, "total_bytes": b} for d, b in busiest]

    json_path = folder / "internet_usage.json"
    csv_path = folder / "internet_usage.csv"
    daily_path = folder / "internet_usage_daily.csv"
    txt_path = folder / "AI_INTERNET_USAGE_REPORT.txt"

    json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    fields = ["application_name", "executable_path", "install_folder", "description", "users",
              "interfaces", "download_bytes", "upload_bytes", "total_bytes", "total_human",
              "share_percent", "active_days", "record_count", "first_seen", "last_seen"]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([C[k] for k in fields])
        for a in apps:
            row = dict(a)
            row["users"] = "; ".join(a.get("users", []))
            row["interfaces"] = "; ".join(a.get("interfaces", []))
            row["total_human"] = human_bytes(a["total_bytes"], lang)
            w.writerow([row.get(k, "") for k in fields])

    dfields = ["date", "application_name", "executable_path", "download_bytes", "upload_bytes", "total_bytes"]
    with daily_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([C[k] for k in dfields])
        for row in daily:
            w.writerow([row.get(k, "") for k in dfields])

    days = data.get("requested_days")
    lines = [
        T["title"], "=" * 58,
        f"{T['generated']}: {data.get('generated_at')}",
        T["period_days"].format(n=days) if days else T["period_all"],
        f"{T['filter_start']}: {data.get('cutoff') or '-'}",
        f"{T['source_range']}: {data.get('source_first_timestamp')} -> {data.get('source_last_timestamp')}",
        f"{T['scanned']}: {data.get('total_rows_in_source')}",
        f"{T['included']}: {data.get('included_rows')}",
        "", T["totals"], "-" * 58,
        f"{T['download']}: {_unit_txt(totals['download_bytes'], lang)}",
        f"{T['upload']}: {_unit_txt(totals['upload_bytes'], lang)}",
        f"{T['total']}: {_unit_txt(totals['total_bytes'], lang)}",
        "", T["ranking"], "-" * 58,
    ]
    if not apps:
        lines.append(T["none"])
    for i, a in enumerate(apps, 1):
        lines += [
            f"{i}. {a['application_name']}",
            f"   {T['download']}: {_unit_txt(a['download_bytes'], lang)}",
            f"   {T['upload']}: {_unit_txt(a['upload_bytes'], lang)}",
            f"   {T['total']}: {_unit_txt(a['total_bytes'], lang)}  [{a['share_percent']}%]",
            f"   {T['folder']}: {a['install_folder'] or T['unknown']}",
            f"   {T['path']}: {a['executable_path'] or T['unknown']}",
        ]
        if a.get("description"):
            lines.append(f"   {T['desc']}: {a['description']}")
        if a.get("users"):
            lines.append(f"   {T['users']}: {', '.join(a['users'])}")
        if a.get("interfaces"):
            lines.append(f"   {T['ifaces']}: {', '.join(a['interfaces'])}")
        lines += [
            f"   {T['active']}: {a['active_days']}",
            f"   {T['records']}: {a['record_count']}",
            f"   {T['first']}: {a['first_seen']}",
            f"   {T['last']}: {a['last_seen']}",
        ]
    if busiest:
        lines += ["", T["busiest"], "-" * 58]
        lines += [f"- {d}: {human_bytes(b, lang)}" for d, b in busiest]
    if data.get("by_interface"):
        lines += ["", T["by_iface"], "-" * 58]
        lines += [f"- {(k if k != '?' else T['unknown'])}: {human_bytes(v, lang)}"
                  for k, v in data["by_interface"].items()]
    lines += ["", T["limits"], "-" * 58]
    lines += [f"- {n}" for n in data["notes"]]
    lines += ["", T["cols"], "-" * 58, ", ".join(data.get("source_columns", [])), "",
              T["companions"] + ":", "- internet_usage.json", "- internet_usage.csv",
              "- internet_usage_daily.csv", "", T["raw"]]
    txt_path.write_text("\n".join(lines), encoding="utf-8-sig")

    return [txt_path.name, json_path.name, csv_path.name, daily_path.name]


def write_table_csv(folder: Path, rows: list, lang: str = "en") -> Path:
    """Save the beginner-mode table."""
    lang = lang if lang in COLS else "en"
    C = COLS[lang]
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"NetUsage_Top_{datetime.now():%Y%m%d_%H%M%S}.csv"
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([C["rank"], C["application_name"], C["total_bytes"], C["total_human"], C["install_folder"]])
        for i, r in enumerate(rows, 1):
            w.writerow([i, r["name"], r["total_bytes"], human_bytes(r["total_bytes"], lang), r["install_folder"]])
    return path
