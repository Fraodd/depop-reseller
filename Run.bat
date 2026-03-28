@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" (
    call ".venv\Scripts\activate.bat"
)

where python >nul 2>&1
if %ERRORLEVEL% equ 0 (
    python -m depop_reseller
    goto after_run
)
where py >nul 2>&1
if %ERRORLEVEL% equ 0 (
    py -3 -m depop_reseller
    goto after_run
)

echo Python was not found. Install Python 3.10+ and add it to PATH.
echo.
echo First-time setup in this folder:
echo   python -m venv .venv
echo   .venv\Scripts\activate
echo   pip install -r requirements.txt
echo   python -m playwright install chromium
goto done

:after_run
if errorlevel 1 (
    echo.
    echo If import or module errors:  pip install -r requirements.txt
    echo If Playwright errors:       python -m playwright install chromium
)

:done
echo.
pause
endlocal
