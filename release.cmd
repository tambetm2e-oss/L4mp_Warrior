@echo off
rem L4mp release: checks, build, SHA256SUMS.txt, README hash and player zip (see release.ps1).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0release.ps1"
if errorlevel 1 echo.& echo FAILED - see the message above.
pause
