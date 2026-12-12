# NetUsage Analyzer

A local Windows desktop application that exports historical per-application network usage from the Windows SRUM database.

## Supported targets

- Windows 10 x64
- Windows 11 x64

The project uses one Python codebase and provides separate build scripts. Build each executable on its target Windows version for the best compatibility assurance.

## Important data limitation

SRUM is a Windows-maintained historical resource-usage database. It does not guarantee a complete accounting of every byte transferred by every application. The report explicitly identifies its source and limitations. The selected 7/14/30-day period is a rolling window ending at the time of analysis, limited to records that actually exist in SRUM.

## External parser

This project uses **SrumECmd** by Eric Zimmerman to read SRUM. It is not included in this source archive.

1. Download the **.NET Framework 4.7.2** build from the official project page:
   https://github.com/EricZimmerman/Srum
2. Extract the complete SrumECmd distribution.
3. Copy `SrumECmd.exe` and all companion DLL/dependency files into this project's `tools` directory.
4. Confirm that the tool runs on the target Windows version. The .NET Framework 4.7.2 build requires .NET Framework 4.7.2 or later.
5. Review the upstream license and notices before redistributing the bundled parser inside a public application.

The application itself is offline during analysis. Downloading the parser and installing the build tools requires internet access during preparation.

## Build prerequisites

On the build computer:

- Python 3.10 or later (64-bit)
- Internet access for installing PyInstaller
- The SrumECmd .NET Framework build in `tools/`

Build on Windows 10:
```bat
build_win10.bat
```

Build on Windows 11:
```bat
build_win11.bat
```

Output:
- `dist/NetUsageAnalyzer_Win10.exe`
- `dist/NetUsageAnalyzer_Win11.exe`

PyInstaller does not cross-compile Windows executables for different Windows versions. Run the corresponding script on the target OS. Both build scripts use the same source.

## Run

1. Launch the executable.
2. Select 7, 14, or 30 days.
3. Choose a destination folder (Desktop is the default).
4. Click **Analyze Internet Usage**.
5. Approve the Windows UAC administrator prompt.
6. Open the generated `NetUsage_Report_YYYYMMDD_HHMMSS` folder.

## Output files

- `AI_INTERNET_USAGE_REPORT.txt` — readable, AI-friendly summary
- `internet_usage.json` — structured machine-readable report
- `internet_usage.csv` — application totals
- `internet_usage_daily.csv` — daily totals per application
- `srum_raw/` — original CSV exports from SrumECmd
- `srum_extraction_log.txt` — parser command and diagnostic output

## Privacy

All analysis and report generation occur locally. The app does not send usage data to a server. Reports may contain application paths and usage patterns; treat them as private.

## Known limitations

- Application names depend on the identifiers available in SRUM and the optional SOFTWARE hive mapping.
- Some SRUM versions may change CSV field names. The parser detects common sent/received byte column names and stops rather than inventing totals if it cannot identify them.
- This first release does not provide destination IP/domain attribution. SRUM per-application usage totals should not be confused with a full packet capture.
- .NET Framework 4.7.2 or later is required by the bundled SrumECmd build. Many Windows 10/11 systems already include a compatible .NET Framework version, but this must be verified on each target.
