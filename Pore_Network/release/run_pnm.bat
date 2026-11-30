@echo off
setlocal
cd /d "%~dp0"
if not exist "input" mkdir "input"
if not exist "output" mkdir "output"
if not exist "SoilPoreNetworkCUDA.exe" (
  echo [ERROR] SoilPoreNetworkCUDA.exe not found.
  pause
  exit /b 1
)
"%~dp0SoilPoreNetworkCUDA.exe" "%~dp0config_pnm.txt"
set "pnm_error=%ERRORLEVEL%"
echo.
echo Exit code: %pnm_error%
pause
exit /b %pnm_error%
