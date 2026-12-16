@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist "..\.venv\Scripts\python.exe" (
    "..\.venv\Scripts\python.exe" -c "import sys; exit(sys.version_info[:2] != (3, 12))" >nul 2>&1
    if not errorlevel 1 (
        "..\.venv\Scripts\python.exe" -B start_pulse.py %*
        goto finished
    )
)
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 (
    py -3.12 -B start_pulse.py %*
    goto finished
)
python -c "import sys; exit(sys.version_info[:2] != (3, 12))" >nul 2>&1
if not errorlevel 1 (
    python -B start_pulse.py %*
    goto finished
)
echo Python 3.12 was not found. Install Python 3.12 with the Windows launcher,
echo add it to PATH, or place a working .venv in the extracted package root.
cmd /c exit 1
:finished
set "PULSE_EXIT=%errorlevel%"
popd
if not "%PULSE_EXIT%"=="0" if "%~1"=="" pause
exit /b %PULSE_EXIT%
