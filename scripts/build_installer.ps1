$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root "venv\Scripts\python.exe"
$Iscc = "D:\Software\Inno Setup 6\ISCC.exe"

if (-not (Test-Path $Python)) {
    throw "Python venv not found: $Python"
}

if (-not (Test-Path $Iscc)) {
    throw "Inno Setup compiler not found: $Iscc"
}

Set-Location $Root

& $Python -m pytest
& $Python -m PyInstaller --clean --noconfirm photolith_resist_manager.spec

if (-not (Test-Path (Join-Path $Root "release"))) {
    New-Item -ItemType Directory -Path (Join-Path $Root "release") | Out-Null
}

& $Iscc (Join-Path $Root "installer\photolith_resist_manager.iss")

Write-Host ""
Write-Host "Installer built under: $Root\release"
