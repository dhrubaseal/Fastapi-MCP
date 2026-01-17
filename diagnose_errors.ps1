# Diagnose chat query failures

Write-Host "=== Diagnosing Chat Query Failures ===" -ForegroundColor Cyan
Write-Host ""

Write-Host "1. Checking Gateway Logs (last 30 lines):" -ForegroundColor Yellow
Write-Host "=" * 60 -ForegroundColor Gray
docker logs fastapi-mcp-gateway --tail 30

Write-Host "`n2. Checking Orchestrator Logs (last 30 lines):" -ForegroundColor Yellow
Write-Host "=" * 60 -ForegroundColor Gray
docker logs fastapi-mcp-orchestrator --tail 30

Write-Host "`n3. Checking Graph Query Agent Logs:" -ForegroundColor Yellow
Write-Host "=" * 60 -ForegroundColor Gray
docker logs fastapi-mcp-graph-query --tail 20

Write-Host "`n4. Checking Code Analyst Logs:" -ForegroundColor Yellow
Write-Host "=" * 60 -ForegroundColor Gray
docker logs fastapi-mcp-code-analyst --tail 20

Write-Host "`n5. Testing Orchestrator Directly:" -ForegroundColor Yellow
Write-Host "=" * 60 -ForegroundColor Gray
try {
    $testBody = @{
        tool = "orchestrate_query"
        arguments = @{
            query = "test"
            session_id = "test-session"
        }
    } | ConvertTo-Json
    
    $response = Invoke-RestMethod -Uri "http://localhost:8001/mcp/call_tool" `
        -Method POST `
        -ContentType "application/json" `
        -Body $testBody `
        -ErrorAction Stop
    
    Write-Host "  ✓ Orchestrator responded" -ForegroundColor Green
    Write-Host "  Response: $($response | ConvertTo-Json -Depth 2)" -ForegroundColor Gray
} catch {
    Write-Host "  ✗ Orchestrator call failed" -ForegroundColor Red
    Write-Host "  Error: $($_.Exception.Message)" -ForegroundColor Red
}

Write-Host "`n=== Common Issues ===" -ForegroundColor Cyan
Write-Host "1. Empty Knowledge Graph:" -ForegroundColor Yellow
Write-Host "   - Graph shows 0 nodes/relationships" -ForegroundColor Gray
Write-Host "   - Solution: Index a repository first" -ForegroundColor White
Write-Host "`n2. Missing ANTHROPIC_API_KEY:" -ForegroundColor Yellow
Write-Host "   - Check .env file has valid API key" -ForegroundColor Gray
Write-Host "   - Restart containers after setting key" -ForegroundColor White
Write-Host "`n3. Orchestrator Errors:" -ForegroundColor Yellow
Write-Host "   - Check orchestrator logs above" -ForegroundColor Gray
Write-Host "   - May need to rebuild containers" -ForegroundColor White
