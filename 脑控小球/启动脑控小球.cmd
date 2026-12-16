@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
echo 正在加载脑控小球，请稍候…
"runtime\python.exe" -I -S -B -X utf8 -u "app\game.py"
if errorlevel 1 pause
