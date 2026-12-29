@echo off
REM build-windows-player.bat — Build GhostTraxPlayer EXE and NSIS installer on Windows.
REM Requires Python 3.10+ and Node.js 20+. Zero FFmpeg required.

setlocal

cd /d "%~dp0"

echo [1/4] Installing Python build dependencies...
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt pyinstaller --quiet
if errorlevel 1 exit /b 1

echo [2/4] Building Svelte 5 frontend...
pushd frontend
call npm ci --no-audit --no-fund
if errorlevel 1 (
    popd
    exit /b 1
)
call npm run build
if errorlevel 1 (
    popd
    exit /b 1
)
popd

echo [3/4] Bundling dist\GhostTraxPlayer.exe...
pyinstaller --clean --noconfirm GhostTraxPlayer.spec
if errorlevel 1 exit /b 1

echo [4/4] Building NSIS installer (if available)...
if exist "C:\Program Files (x86)\NSIS\makensis.exe" (
    "C:\Program Files (x86)\NSIS\makensis.exe" installer.nsi
) else if exist "C:\Program Files\NSIS\makensis.exe" (
    "C:\Program Files\NSIS\makensis.exe" installer.nsi
) else (
    echo NSIS not found; skipping GhostTraxPlayer_Setup.exe.
)

echo Build complete.
dir dist\GhostTraxPlayer.exe
if exist GhostTraxPlayer_Setup.exe dir GhostTraxPlayer_Setup.exe
