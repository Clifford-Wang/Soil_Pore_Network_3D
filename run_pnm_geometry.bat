@echo off
setlocal
cd /d "%~dp0"
if not exist "input" mkdir "input"
if not exist "output" mkdir "output"
if not exist "SoilPoreNetworkGeometry.exe" (
 echo [ERROR] SoilPoreNetworkGeometry.exe is missing.
 pause
 exit /b 1
)
"SoilPoreNetworkGeometry.exe" "%~dp0config_pnm_geometry.txt"
set "exit_code=%ERRORLEVEL%"
echo Exit code: %exit_code%
pause
exit /b %exit_code%
