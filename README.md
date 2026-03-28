# Depop Reseller

Desktop application for **keyword-based Depop search scraping**, local SQLite history, median/IQR valuation heuristics, deal scoring, and optional desktop / Discord alerts. Includes a **CLI** for automation and **CSV export**.
\

## Screenshot

![Depop Reseller main window — search panel, last-run log, and results table](docs/images/ui-preview.png)

## Requirements

- Python **3.10+** (3.11+ recommended; `tomllib` is built-in on 3.11+)
- Windows, macOS, or Linux (GUI tested for Windows; PySide6 is cross-platform)
- [Playwright](https://playwright.dev/python/) Chromium browser

## Setup

```powershell
cd "c:\Users\mpcon\Downloads\Depop Reseller"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```
### Quick start (Windows)

1. Install Python 3.10+ and complete **Setup** once (`venv`, `pip install`, `playwright` as above).
2. Double-click **[`Run.bat`](Run.bat)** in the project root. It activates `.venv` if present, then runs `python -m depop_reseller`, and pauses so you can read any errors.

## Run (GUI)

```powershell
python -m depop_reseller
```

Or after `pip install -e .`:

```powershell
depop-reseller
```


## License

MIT — see [LICENSE](LICENSE).
