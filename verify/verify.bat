@echo off
cd /d "%~dp0"
set PY=
if exist C:\Python27\python.exe set PY=C:\Python27\python.exe
if "%PY%"=="" (py -2.7 -c "import sys" >nul 2>nul && set PY=py -2.7)
if "%PY%"=="" (
  echo Python 2.7 was not found. Install it or edit this file to point at python.exe 2.7.
  pause
  exit /b 1
)
%PY% -B verify.py
pause
