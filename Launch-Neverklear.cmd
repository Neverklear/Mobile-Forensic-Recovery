@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo Python 3 is required to run Neverklear Desktop.
    pause
    exit /b 1
)
python -c "import reportlab, playwright" >nul 2>nul
if errorlevel 1 (
    echo Installing the one-time PDF reporting dependency...
    python -m pip install --disable-pip-version-check -r "desktop\requirements.txt"
    if errorlevel 1 (
        echo PDF dependency installation failed. Check Python and Internet access.
        pause
        exit /b 1
    )
)
python "desktop\viewer.py"
if errorlevel 1 (
    echo Neverklear exited with an error. Inspect the messages above.
    pause
    exit /b 1
)
endlocal
