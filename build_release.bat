@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Builds release_exe\MW3_Arabic.exe (without any game files: code + DejaVu fonts + work\arabic only).
python -c "import PyInstaller, PIL, numpy" 2>nul || python -m pip install --upgrade pyinstaller pillow numpy
if errorlevel 1 exit /b 1
if not exist "release_exe" mkdir "release_exe"
python -m PyInstaller --clean --noconfirm --distpath release_exe MW3_Arabic.spec
if errorlevel 1 exit /b 1
echo.
echo Result: release_exe\MW3_Arabic.exe
if /i not "%~1"=="--nopause" pause
