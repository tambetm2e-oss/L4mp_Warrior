@echo off
rem L4mp Installer 1.1.7 (.NET 8 target, rolls forward to 9/10, single file) - build and assemble the release folder.
setlocal
cd /d "%~dp0"
where dotnet >nul 2>nul || (echo dotnet not found. Install the .NET 8 SDK or newer ^(aka.ms/dotnet/download^). & pause & exit /b 1)
dotnet --version
if exist out rmdir /s /q out
dotnet publish L4mp-Installer.csproj -c Release -o out\pub || goto fail
mkdir "out\L4mp-1.1.7" || goto fail
copy /y out\pub\L4mp-Installer.exe "out\L4mp-1.1.7\L4mp-Installer.exe" >nul || goto fail
xcopy payload "out\L4mp-1.1.7\payload" /e /i /y /q >nul || goto fail
copy /y INSTALL.txt "out\L4mp-1.1.7\INSTALL.txt" >nul || goto fail
echo.
echo OK. Release folder: out\L4mp-1.1.7
echo Zip that whole folder for players (exe + payload folder + INSTALL.txt).
pause
exit /b 0
:fail
echo BUILD FAILED - send the error lines above.
pause
exit /b 1
