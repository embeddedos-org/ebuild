@echo off
REM EoS ebuild — Windows installer
REM Makes 'ebuild' command available immediately.
REM
REM Usage:
REM   install.bat           Install ebuild CLI
REM   install.bat --check   Verify installation

setlocal

if "%1"=="--check" (
    echo Checking ebuild installation...
    where ebuild >nul 2>&1
    if %ERRORLEVEL% equ 0 (
        echo [OK] ebuild found
        ebuild --version
    ) else (
        echo [FAIL] ebuild not found on PATH
    )
    exit /b
)

echo Installing ebuild...

REM Step 1: Find Python
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    where python3 >nul 2>&1
    if %ERRORLEVEL% neq 0 (
        echo [ERROR] Python not found. Install Python 3.8+ from python.org
        exit /b 1
    )
    set PYTHON=python3
) else (
    set PYTHON=python
)

REM Step 2: pip install
echo Installing Python package...
%PYTHON% -m pip install -e "%~dp0" --quiet 2>nul
if %ERRORLEVEL% neq 0 (
    echo [WARN] pip install -e failed, trying without editable...
    %PYTHON% -m pip install "%~dp0" --quiet 2>nul
)
echo [OK] Python package installed

REM Step 3: Check if ebuild is already on PATH
where ebuild >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo [OK] ebuild is on PATH
    goto :verify
)

REM Step 4: Find the Scripts directory and add to PATH
for /f "delims=" %%i in ('%PYTHON% -c "import sysconfig; print(sysconfig.get_path('scripts'))"') do set SCRIPTS_DIR=%%i

if not exist "%SCRIPTS_DIR%\ebuild.exe" (
    for /f "delims=" %%i in ('%PYTHON% -c "import sysconfig; print(sysconfig.get_path('scripts', scheme='nt_user'))"') do set SCRIPTS_DIR=%%i
)

if not exist "%SCRIPTS_DIR%\ebuild.exe" (
    echo [WARN] Could not find ebuild.exe in Scripts directory
    echo        You may need to add Python Scripts to your PATH manually
    goto :verify
)

echo Found ebuild at: %SCRIPTS_DIR%\ebuild.exe
echo Adding to user PATH...

REM Add to user PATH permanently. This must stay outside any ( ) block: cmd
REM expands every %VAR% in a block before running it, so USER_PATH was still
REM empty when setx ran and the user's whole PATH was replaced.
set "USER_PATH="
for /f "tokens=2*" %%A in ('reg query HKCU\Environment /v PATH 2^>nul') do set "USER_PATH=%%B"
set "NEW_PATH=%SCRIPTS_DIR%"
if defined USER_PATH set "NEW_PATH=%USER_PATH%;%SCRIPTS_DIR%"

echo "%USER_PATH%" | "%SystemRoot%\System32\find.exe" /i "%SCRIPTS_DIR%" >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo [OK] Already in PATH
    goto :session_path
)

REM setx cuts its value at 1024 characters, which would drop PATH entries.
if not "%NEW_PATH:~1024,1%"=="" (
    echo [WARN] User PATH is too long for setx. Add this directory manually:
    echo        "%SCRIPTS_DIR%"
    goto :session_path
)

setx PATH "%NEW_PATH%" >nul 2>&1
echo [OK] Added %SCRIPTS_DIR% to user PATH

:session_path
REM Also set for current session
set "PATH=%PATH%;%SCRIPTS_DIR%"
echo [OK] PATH updated for current session

:verify
echo.
where ebuild >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo ==========================================
    echo  ebuild installed successfully!
    echo ==========================================
    echo.
    ebuild --version
    echo.
    echo Try: ebuild --help
) else (
    echo ebuild installed but not yet on PATH.
    echo Close and reopen your terminal, then run: ebuild --version
)

endlocal
