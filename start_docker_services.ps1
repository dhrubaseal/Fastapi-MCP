# Script to check Docker and start services

Write-Host "Checking Docker Desktop status..." -ForegroundColor Cyan

# Check if Docker is running
try {
    $dockerInfo = docker info 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✓ Docker Desktop is running" -ForegroundColor Green
    } else {
        Write-Host "✗ Docker Desktop is not running" -ForegroundColor Red
        Write-Host "`nPlease start Docker Desktop and wait for it to fully start, then run this script again." -ForegroundColor Yellow
        Write-Host "You can start Docker Desktop from:" -ForegroundColor Yellow
        Write-Host "  - Start Menu > Docker Desktop" -ForegroundColor Yellow
        Write-Host "  - Or search for 'Docker Desktop' in Windows search" -ForegroundColor Yellow
        exit 1
    }
} catch {
    Write-Host "✗ Docker Desktop is not running" -ForegroundColor Red
    Write-Host "`nPlease start Docker Desktop and wait for it to fully start, then run this script again." -ForegroundColor Yellow
    exit 1
}

Write-Host "`nStarting services with docker-compose..." -ForegroundColor Cyan
docker-compose up -d

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n✓ Services are starting..." -ForegroundColor Green
    Write-Host "`nWaiting for services to be healthy (this may take 30-60 seconds)..." -ForegroundColor Yellow
    
    # Wait a bit and check status
    Start-Sleep -Seconds 10
    
    Write-Host "`nService Status:" -ForegroundColor Cyan
    docker-compose ps
    
    Write-Host "`nTo view logs:" -ForegroundColor Cyan
    Write-Host "  docker-compose logs -f <service-name>" -ForegroundColor Gray
    Write-Host "`nTo check all services are healthy:" -ForegroundColor Cyan
    Write-Host "  docker-compose ps" -ForegroundColor Gray
    Write-Host "`nTo stop services:" -ForegroundColor Cyan
    Write-Host "  docker-compose down" -ForegroundColor Gray
} else {
    Write-Host "`n✗ Failed to start services" -ForegroundColor Red
    Write-Host "Check the error messages above for details." -ForegroundColor Yellow
    exit 1
}
