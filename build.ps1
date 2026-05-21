Write-Host "=== Folder Locker - Build Script ===" -ForegroundColor Cyan
Write-Host ""

# Install dependencies
Write-Host "[1/3] Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt
if ($?) { Write-Host "  Done." -ForegroundColor Green } else { exit 1 }

# Clean previous build artifacts
Write-Host "[2/3] Cleaning previous builds..." -ForegroundColor Yellow
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue "build", "*.spec"
cmd /c "del /f /q `"$PWD\dist\FolderLocker.exe`" 2>nul" 2>$null
Write-Host "  Done." -ForegroundColor Green

# Build with PyInstaller (to temp dir first to avoid locked-file issues)
Write-Host "[3/3] Building FolderLocker.exe..." -ForegroundColor Yellow
$tmpDir = Join-Path $env:TEMP "folderlocker_build_$(Get-Random)"
New-Item -ItemType Directory -Path $tmpDir -Force | Out-Null

pyinstaller --onefile --windowed --name "FolderLocker" `
    --uac-admin `
    --distpath $tmpDir `
    --workpath "$tmpDir\build" `
    --noconfirm `
    --clean `
    folder_locker.py

if ($?) {
    if (-not (Test-Path "dist")) { New-Item -ItemType Directory -Path "dist" -Force | Out-Null }
    Copy-Item (Join-Path $tmpDir "FolderLocker.exe") "$PWD\dist\FolderLocker.exe" -Force
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $tmpDir

    Write-Host ""
    Write-Host "=== BUILD COMPLETE ===" -ForegroundColor Green
    Write-Host "Output: $PWD\dist\FolderLocker.exe" -ForegroundColor Cyan
    $size = (Get-Item "$PWD\dist\FolderLocker.exe").Length / 1MB
    Write-Host "Size: $([math]::Round($size, 2)) MB" -ForegroundColor Cyan
} else {
    Write-Host "BUILD FAILED!" -ForegroundColor Red
    exit 1
}
