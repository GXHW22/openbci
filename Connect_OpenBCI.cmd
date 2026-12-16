@echo off
setlocal
chcp 65001 >nul
echo 将切换 WiFi 到 OpenBCI-AC3D，可能临时断网。按 Ctrl+C 取消。
pause
netsh wlan connect name="OpenBCI-AC3D" ssid="OpenBCI-AC3D"
if errorlevel 1 goto failed
for /L %%i in (1,1,10) do (
  timeout /t 2 /nobreak >nul
  netsh wlan show interfaces | findstr /i /c:"OpenBCI-AC3D" >nul && (
    curl.exe --noproxy "*" --max-time 2 -fsS http://192.168.4.1/board && goto ready
  )
)
:failed
echo 无法读取板卡。请检查热点、电池和 WiFi Shield 状态。
pause
exit /b 1
:ready
echo.
echo 板卡接口已响应。请在 GUI 中选 STATIC IP 并输入 192.168.4.1。
pause
