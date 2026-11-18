# Build single-file DocGuard.exe (PyInstaller, onefile + windowed)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "Missing .venv. Create it first (see README)."
}

& .\.venv\Scripts\python.exe -m pip install "pyinstaller>=6" -q
& .\.venv\Scripts\python.exe -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name DocGuard `
    --add-data "templates/reference.docx;templates" `
    --paths src `
    packaging\entry.py

if (Test-Path "dist\DocGuard.exe") {
    $size = [math]::Round((Get-Item "dist\DocGuard.exe").Length / 1MB, 1)
    Write-Output "Built: dist\DocGuard.exe ($size MB)"
} else {
    throw "Build failed: dist\DocGuard.exe not found"
}
