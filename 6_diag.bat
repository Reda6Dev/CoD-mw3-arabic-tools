@echo off
chcp 65001 >nul
cd /d "%~dp0tools"
python diag.py
echo.
echo Send work\diag_report.txt to Claude.
pause
