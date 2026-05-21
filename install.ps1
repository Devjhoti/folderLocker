# Folder Locker - Quick Install Script
# Run this as Administrator to install Folder Locker

$AppName = "Folder Locker"
$ExeName = "FolderLocker.exe"
$SourcePath = Join-Path $PSScriptRoot "dist" $ExeName
$InstallDir = Join-Path $env:ProgramFiles $AppName
$StartMenuDir = Join-Path ([Environment]::GetFolderPath("CommonStartMenu")) "Programs\$AppName"
$DesktopDir = [Environment]::GetFolderPath("Desktop")

# Check if running as admin
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "Please run this script as Administrator!" -ForegroundColor Red
    Write-Host "Right-click PowerShell and select 'Run as Administrator'" -ForegroundColor Yellow
    pause
    exit 1
}

# Check source
if (-not (Test-Path $SourcePath)) {
    Write-Host "Error: $SourcePath not found!" -ForegroundColor Red
    Write-Host "Run 'build.ps1' first to build the executable." -ForegroundColor Yellow
    pause
    exit 1
}

Write-Host "Installing $AppName..." -ForegroundColor Cyan

# Create installation directory
if (-not (Test-Path $InstallDir)) {
    New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null
}

# Copy executable
Copy-Item -Path $SourcePath -Destination (Join-Path $InstallDir $ExeName) -Force
Write-Host "  Copied to: $InstallDir" -ForegroundColor Green

# Create Start Menu shortcut
if (-not (Test-Path $StartMenuDir)) {
    New-Item -ItemType Directory -Path $StartMenuDir -Force | Out-Null
}
$wshell = New-Object -ComObject WScript.Shell
$shortcut = $wshell.CreateShortcut((Join-Path $StartMenuDir "$AppName.lnk"))
$shortcut.TargetPath = Join-Path $InstallDir $ExeName
$shortcut.WorkingDirectory = $InstallDir
$shortcut.Save()
Write-Host "  Start Menu shortcut created" -ForegroundColor Green

# Create Desktop shortcut
$desktopShortcut = $wshell.CreateShortcut((Join-Path $DesktopDir "$AppName.lnk"))
$desktopShortcut.TargetPath = Join-Path $InstallDir $ExeName
$desktopShortcut.WorkingDirectory = $InstallDir
$desktopShortcut.Save()
Write-Host "  Desktop shortcut created" -ForegroundColor Green

Write-Host ""
Write-Host "=== INSTALLATION COMPLETE ===" -ForegroundColor Green
Write-Host "You can now launch '$AppName' from the Start Menu or Desktop." -ForegroundColor Cyan
Write-Host ""
Write-Host "IMPORTANT:" -ForegroundColor Yellow
Write-Host "  - Locked folder data is stored in: $([Environment]::GetFolderPath('ApplicationData'))\FolderLocker" -ForegroundColor Yellow
Write-Host "  - To uninstall, delete the installation folder and shortcuts." -ForegroundColor Yellow
pause
