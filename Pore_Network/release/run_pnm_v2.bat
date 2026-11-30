@echo off
setlocal
cd /d "%~dp0"
if not exist "input" mkdir "input"
if not exist "output" mkdir "output"
if not exist "SoilPoreNetworkCUDA_v2.exe" (
  echo [ERROR] SoilPoreNetworkCUDA_v2.exe not found. Download the PNM v2 release.
  pause
  exit /b 1
)
"SoilPoreNetworkCUDA_v2.exe" "%~dp0config_pnm_v2.txt"
set "pnm_error=%ERRORLEVEL%"
echo.
echo Program returned %pnm_error%.
pause
exit /b %pnm_error%
