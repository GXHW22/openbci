@echo off
cd /d "%~dp0"
chcp 65001 >nul
"..\脑控小球\runtime\python.exe" -X utf8 -u experiment.py --demo
pause
