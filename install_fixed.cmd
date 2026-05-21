@echo off
echo Installing Folder Locker (fixed version)...
echo.

if not "%1"=="admin" (
    echo Requesting administrator privileges...
    powershell -Command "Start-Process '%~f0' 'admin' -Verb RunAs"
    exit /b
)

set INSTALL_DIR=%ProgramFiles%\Folder Locker
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

copy /y "%~dp0dist\FolderLocker.exe" "%INSTALL_DIR%\FolderLocker.exe"
echo   Copied to: %INSTALL_DIR%

powershell -Command "$ws = New-Object -ComObject WScript.Shell; $sc = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Folder Locker.lnk'); $sc.TargetPath = '%INSTALL_DIR%\FolderLocker.exe'; $sc.WorkingDirectory = '%INSTALL_DIR%'; $sc.Save()"
echo   Desktop shortcut created

echo.
echo === INSTALLATION COMPLETE ===
echo You can now launch Folder Locker from the desktop shortcut.
timeout /t 3 /nobreak >nul
