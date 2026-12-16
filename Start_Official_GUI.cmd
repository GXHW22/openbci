@echo off
setlocal
cd /d "%~dp0Official_3.3.2\application.windows64"
tasklist /fi "imagename eq OpenBCIHub.exe" | findstr /i "OpenBCIHub.exe" >nul
if errorlevel 1 start "" /D "OpenBCIHub" "OpenBCIHub\OpenBCIHub.exe"
for /L %%i in (1,1,30) do (
  netstat -ano -p TCP | findstr /L "127.0.0.1:10996" | findstr "LISTENING" >nul && goto ready
  timeout /t 1 /nobreak >nul
)
echo Hub not listening on 127.0.0.1:10996
pause
exit /b 1
:ready
cd OpenBCI_GUI
start "" "java\bin\javaw.exe" -Djava.library.path=lib -cp "lib/*" jdk.nashorn.tools.Shell "%~dp0official_local.js"
