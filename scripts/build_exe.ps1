# Build single-file FidelityGate.exe (PyInstaller, onefile + windowed)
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
    --name FidelityGate `
    --add-data "templates/reference.docx;templates" `
    --paths src `
    packaging\entry.py

if (Test-Path "dist\FidelityGate.exe") {
    $size = [math]::Round((Get-Item "dist\FidelityGate.exe").Length / 1MB, 1)
    Write-Output "Built: dist\FidelityGate.exe ($size MB)"
} else {
    throw "Build failed: dist\FidelityGate.exe not found"
}
