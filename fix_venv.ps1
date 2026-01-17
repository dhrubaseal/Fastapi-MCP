# Fix or recreate virtual environment

Write-Host "=== Virtual Environment Fix ===" -ForegroundColor Cyan
Write-Host ""

# Check if venv exists
if (Test-Path "venv") {
    Write-Host "Removing corrupted virtual environment..." -ForegroundColor Yellow
    Remove-Item -Recurse -Force venv
}

Write-Host "Creating new virtual environment..." -ForegroundColor Cyan
python -m venv venv

Write-Host "`nVirtual environment created!" -ForegroundColor Green
Write-Host "`nTo activate it, run:" -ForegroundColor Yellow
Write-Host "  .\venv\Scripts\Activate.ps1" -ForegroundColor White
Write-Host "`nOr use the helper script:" -ForegroundColor Yellow
Write-Host "  .\activate_venv.ps1" -ForegroundColor White
Write-Host "`nThen install dependencies:" -ForegroundColor Yellow
Write-Host "  pip install -e ." -ForegroundColor White
Write-Host "  pip install -e '.[dev]'" -ForegroundColor White
