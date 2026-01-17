# Check configuration and diagnose issues

Write-Host "=== Configuration Check ===" -ForegroundColor Cyan
Write-Host ""

# Check if .env file exists
if (Test-Path ".env") {
    Write-Host "✓ .env file exists" -ForegroundColor Green
    Write-Host "`nChecking ANTHROPIC_API_KEY..." -ForegroundColor Yellow
    $envContent = Get-Content .env
    $hasKey = $envContent | Select-String "ANTHROPIC_API_KEY"
    if ($hasKey -and $hasKey -notmatch "^\s*#") {
        $keyLine = $hasKey -replace ".*ANTHROPIC_API_KEY\s*=\s*", ""
        if ($keyLine -and $keyLine -ne "your_key_here" -and $keyLine.Length -gt 10) {
            Write-Host "  ✓ ANTHROPIC_API_KEY is set" -ForegroundColor Green
        } else {
            Write-Host "  ✗ ANTHROPIC_API_KEY is not properly configured" -ForegroundColor Red
            Write-Host "    Update .env file with your actual API key" -ForegroundColor Yellow
        }
    } else {
        Write-Host "  ✗ ANTHROPIC_API_KEY not found in .env" -ForegroundColor Red
    }
} else {
    Write-Host "✗ .env file not found" -ForegroundColor Red
    Write-Host "`nCreate .env file from template:" -ForegroundColor Yellow
    Write-Host "  cp env_example.sh .env" -ForegroundColor White
    Write-Host "  # Then edit .env and add your ANTHROPIC_API_KEY" -ForegroundColor White
}

Write-Host "`n=== Service Logs Check ===" -ForegroundColor Cyan
Write-Host "`nChecking gateway logs for errors..." -ForegroundColor Yellow
docker logs fastapi-mcp-gateway --tail 20 2>&1 | Select-String -Pattern "error|Error|ERROR|500|exception|Exception" -Context 2

Write-Host "`nChecking orchestrator logs..." -ForegroundColor Yellow
docker logs fastapi-mcp-orchestrator --tail 20 2>&1 | Select-String -Pattern "error|Error|ERROR|500|exception|Exception" -Context 2

Write-Host "`n=== Recommendations ===" -ForegroundColor Cyan
Write-Host "1. Index a repository first (required for chat queries):" -ForegroundColor Yellow
Write-Host "   python test_application.py" -ForegroundColor White
Write-Host "   # This will run indexing test" -ForegroundColor Gray
Write-Host "`n2. Or index manually:" -ForegroundColor Yellow
Write-Host "   `$body = @{repository_url = 'https://github.com/tiangolo/fastapi.git'} | ConvertTo-Json" -ForegroundColor White
Write-Host "   Invoke-RestMethod -Uri 'http://localhost:8000/api/index' -Method POST -ContentType 'application/json' -Body `$body" -ForegroundColor White
Write-Host "`n3. Ensure ANTHROPIC_API_KEY is set in .env file" -ForegroundColor Yellow
