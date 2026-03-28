## Windows (amd64) — PyInstaller bundle

1. Download **`depop-reseller-0.1.0-windows-amd64.zip`** and extract it.
2. Open **`depop_reseller\depop_reseller.exe`** inside the extracted folder.

### Playwright / Chromium (required for scans)

The scraper needs Chromium. On a PC with **Python** and **Playwright** installed:

```powershell
python -m playwright install chromium
```

Alternatively, copy the folder `%LOCALAPPDATA%\ms-playwright` from a machine that already ran that command to the same path on the new PC.

### Prefer running from source?

See the [README](https://github.com/Fraodd/depop-reseller#setup): `pip install -r requirements.txt`, `python -m playwright install chromium`, then `python -m depop_reseller` or **`Run.bat`**.
