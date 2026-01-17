# Rebuild containers and test

Write-Host "=== Rebuilding Containers ===" -ForegroundColor Cyan
Write-Host ""

Write-Host "Stopping containers..." -ForegroundColor Yellow
docker-compose down

Write-Host "`nRebuilding containers..." -ForegroundColor Yellow
docker-compose build --no-cache

Write-Host "`nStarting containers..." -ForegroundColor Yellow
docker-compose up -d

Write-Host "`nWaiting for services to be healthy (30 seconds)..." -ForegroundColor Yellow
Start-Sleep -Seconds 30

Write-Host "`nChecking service status..." -ForegroundColor Yellow
docker-compose ps

Write-Host "`n=== Ready to Test ===" -ForegroundColor Green
Write-Host "Run the test script:" -ForegroundColor Cyan
Write-Host "  python test_application.py" -ForegroundColor White
