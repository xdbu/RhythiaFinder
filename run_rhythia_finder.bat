@echo off
cd /d "%~dp0"

if exist "%~dp0RhythiaFinder.exe" (
    start "" "%~dp0RhythiaFinder.exe" %*
    exit /b 0
)

:: Fallback to Python 3.11 windowed interpreter (no lingering terminal window)
if exist "%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe" (
    start "" "%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe" "%~dp0rhythia_finder.py" %*
    exit /b 0
)

where pyw >nul 2>&1
if %errorlevel%==0 (
    start "" pyw -3.11 "%~dp0rhythia_finder.py" %*
    exit /b 0
)

start "" pythonw "%~dp0rhythia_finder.py" %*
exit /b 0
