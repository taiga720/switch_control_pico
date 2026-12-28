@echo off
setlocal

set "PROJECT_ROOT=%~dp0"
set "POKECON_DIR=%PROJECT_ROOT%Poke-Controller-Modified-Extension\SerialController"
set "VENV_DIR=%POKECON_DIR%\.venv"
set "VENV_PYTHON=%VENV_DIR%\Scripts\python.exe"
set "REQUIREMENTS=%PROJECT_ROOT%Poke-Controller-Modified-Extension\requirements.txt"

if not exist "%VENV_PYTHON%" (
    py -3.12 -c "import sys" >nul 2>&1
    if errorlevel 1 (
        py -3 -c "import sys; raise SystemExit(sys.version_info < (3, 12))" >nul 2>&1
        if errorlevel 1 (
            echo Python 3.12 or newer is required. Install Python and try again.
            if not defined POKECON_NO_PAUSE pause
            exit /b 1
        )
        py -3 -m venv "%VENV_DIR%"
    ) else (
        py -3.12 -m venv "%VENV_DIR%"
    )
    if errorlevel 1 (
        echo Failed to create the PokeCon virtual environment.
        if not defined POKECON_NO_PAUSE pause
        exit /b 1
    )
)

"%VENV_PYTHON%" -c "import hashlib,pathlib,sys; req=pathlib.Path(r'%REQUIREMENTS%'); marker=pathlib.Path(r'%VENV_DIR%\requirements.sha256'); digest=hashlib.sha256(req.read_bytes()).hexdigest(); sys.exit(0 if marker.exists() and marker.read_text()==digest else 1)"
if errorlevel 1 (
    echo Installing or updating PokeCon dependencies in its virtual environment...
    "%VENV_PYTHON%" -m pip install --retries 2 --timeout 15 -r "%REQUIREMENTS%"
    if errorlevel 1 (
        echo Dependency installation failed. Check your internet connection and requirements.
        if not defined POKECON_NO_PAUSE pause
        exit /b 1
    )
    "%VENV_PYTHON%" -c "import hashlib,pathlib; req=pathlib.Path(r'%REQUIREMENTS%'); pathlib.Path(r'%VENV_DIR%\requirements.sha256').write_text(hashlib.sha256(req.read_bytes()).hexdigest())"
    if errorlevel 1 (
        echo Failed to save the dependency version marker.
        if not defined POKECON_NO_PAUSE pause
        exit /b 1
    )
)

cd /d "%POKECON_DIR%"
"%VENV_PYTHON%" Window.py
set "EXIT_CODE=%errorlevel%"
if not "%EXIT_CODE%"=="0" echo PokeCon did not start successfully.
if not defined POKECON_NO_PAUSE pause
exit /b %EXIT_CODE%
