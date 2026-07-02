@echo off
REM build-windows-player.bat — Build GhostTraxPlayer EXE and NSIS installer on Windows.

setlocal

cd /d "%~dp0"

REM Install dependencies if not already installed
python -m pip install --upgrade pip --quiet
python -m pip install pygame pillow pyinstaller --quiet

if not exist ffmpeg.exe (
    echo Downloading ffmpeg for Windows...
    powershell -Command "Invoke-WebRequest -Uri https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip -OutFile ffmpeg.zip"
    powershell -Command "Expand-Archive -Path ffmpeg.zip -DestinationPath . -Force"
    for /d %%D in (ffmpeg-*) do copy "%%D\bin\ffmpeg.exe" ffmpeg.exe
    for /d %%D in (ffmpeg-*) do copy "%%D\bin\ffprobe.exe" ffprobe.exe
    del /q ffmpeg.zip
    for /d %%D in (ffmpeg-*) do rmdir /s /q "%%D"
)

pyinstaller --clean --noconfirm GhostTraxPlayer.spec

if exist "C:\Program Files (x86)\NSIS\makensis.exe" (
    "C:\Program Files (x86)\NSIS\makensis.exe" installer.nsi
) else if exist "C:\Program Files\NSIS\makensis.exe" (
    "C:\Program Files\NSIS\makensis.exe" installer.nsi
) else (
    echo NSIS not found; installer not built.
)

echo Build complete.
dir dist\GhostTraxPlayer.exe
if exist GhostTraxPlayer_Setup.exe dir GhostTraxPlayer_Setup.exe