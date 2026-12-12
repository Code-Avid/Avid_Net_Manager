# Avid Manager

**Check your internet usage.** A simple, offline Windows app that shows how much network data each application has used, read straight from Windows' own SRUM database.

## ⬇️ Download

### **[Download AvidManager.exe](https://github.com/Code-Avid/Avid_Net_Manager/releases/download/v1.0.0/AvidManager_Win11.exe)**

If the link does not work, open the [latest release](https://github.com/YOUR_USERNAME/REPO_NAME/releases/latest) and download **AvidManager.exe** from the *Assets* list.

Windows 10 / 11 (64-bit). No installation needed: download the file and double-click it.

- If Windows SmartScreen shows "Windows protected your PC", click **More info → Run anyway**. The app is not code-signed, so this warning is normal.
- Windows asks for administrator approval (UAC) when you press **Check**. This is required to read the SRUM database.

## What it does

- **Beginner level:** pick *last 24 hours / 7 days / 30 days* and how many apps to show, press **Check**, and get a table with the app name, data used and install location (with a copy button). The table can be saved as CSV.
- **Professional level:** choose any period (as far back as Windows kept data) and export a full report as **TXT, JSON and CSV**, with more detail than the beginner table.
- Persian and English interface and reports, light and dark theme, saves to your Desktop by default (changeable).

## Requirements

- Windows 10 or 11, 64-bit
- WebView2 Runtime (already included in Windows 11 and most Windows 10 installs)
- .NET Framework 4.7.2 or later (already included in most systems)

## Good to know

- SRUM records **all** network traffic, including your local network (for example copying files to a PS4 or another PC on the same router). The numbers are therefore not always "internet" usage. Your router's traffic counter is the accurate source for that.
- Windows usually keeps only about 30 days of SRUM data, so longer periods only contain what exists.
- Some rows show as *Unknown application*: SRUM did not keep a name for them (often services or system traffic).
- Traffic through a VPN/proxy tool may be counted both for the app and for the tunnel.
- SRUM is not a packet capture. The app does not show destination addresses.

## Privacy

Everything runs locally. No data is sent anywhere. Reports can contain application paths and usage patterns, so treat them as private.

## Output files (professional level)

A folder named `NetUsage_Report_YYYYMMDD_HHMMSS` containing:

- `AI_INTERNET_USAGE_REPORT.txt`: readable summary, handy for pasting into an AI assistant
- `internet_usage.json`: structured data
- `internet_usage.csv`: totals per application
- `internet_usage_daily.csv`: daily totals per application
- `srum_raw/`: the original SrumECmd CSV files
- `srum_extraction_log.txt`: parser command and log

## Build from source

```
src/      Python backend
ui/       HTML / CSS / JS interface (ui/js/config.js and ui/js/i18n.js hold the easy settings)
assets/   app icon (app.ico)
tools/    SrumECmd (not included, see below)
```

1. Download the **.NET Framework 4.7.2** build of **SrumECmd** (by Eric Zimmerman) from https://github.com/EricZimmerman/Srum and copy `SrumECmd.exe` with all its DLLs into `tools/`.
2. Put the Persian font at `ui/fonts/Vazir-Bold.ttf` (optional).
3. Run from source: `py -3 -m pip install pywebview` then `py -3 src\main.py`
4. Build the exe: run `build_win11.bat` (or `build_win10.bat`). Output: `dist\AvidManager_Win11.exe`.

PyInstaller does not cross-compile, so build on the Windows version you want to target. An exe built on Windows 11 was also tested on Windows 10 and ran fine.

## License

This project is released under the **MIT License** (see [LICENSE](LICENSE)). Anyone may download, use, modify, fork and redistribute it, including adding their own features. The one condition: **keep the license notice and credit this project as the original source** (for example "Based on Avid Manager by YOUR NAME, https://github.com/YOUR_USERNAME/REPO_NAME").

Third-party parts keep their own licenses: SrumECmd (Eric Zimmerman) is not included in this repository and must be downloaded separately; check its license before redistributing it inside your own build. See `LICENSE-NOTICES.md`.

Forks and improvements are welcome.
