# Test indexer agent directly

Write-Host "=== Testing Indexer Agent Directly ===" -ForegroundColor Cyan
Write-Host ""

Write-Host "1. Checking Indexer Health:" -ForegroundColor Yellow
try {
    $health = Invoke-RestMethod -Uri "http://localhost:8002/health" -ErrorAction Stop
    Write-Host "  [OK] Indexer is healthy" -ForegroundColor Green
    Write-Host "  Status: $($health | ConvertTo-Json)" -ForegroundColor Gray
} catch {
    Write-Host "  [FAIL] Indexer health check failed" -ForegroundColor Red
    Write-Host "  Error: $($_.Exception.Message)" -ForegroundColor Red
}

Write-Host "`n2. Checking Indexer Logs (last 50 lines):" -ForegroundColor Yellow
Write-Host "=" * 60 -ForegroundColor Gray
docker logs fastapi-mcp-indexer --tail 50

Write-Host "`n3. Testing Indexer MCP Call Directly:" -ForegroundColor Yellow
Write-Host "=" * 60 -ForegroundColor Gray
try {
    $testBody = @{
        tool = "index_repository"
        arguments = @{
            repository_url = "https://github.com/tiangolo/fastapi.git"
            incremental = $false
        }
    } | ConvertTo-Json -Depth 3
    
    Write-Host "Sending request to indexer..." -ForegroundColor Cyan
    $response = Invoke-RestMethod -Uri "http://localhost:8002/mcp/call_tool" `
        -Method POST `
        -ContentType "application/json" `
        -Body $testBody `
        -ErrorAction Stop
    
    Write-Host "  [OK] Indexer responded" -ForegroundColor Green
    Write-Host "  Response: $($response | ConvertTo-Json -Depth 3)" -ForegroundColor Gray
} catch {
    Write-Host "  [FAIL] Indexer call failed" -ForegroundColor Red
    Write-Host "  Status Code: $($_.Exception.Response.StatusCode.value__)" -ForegroundColor Red
    Write-Host "  Error: $($_.Exception.Message)" -ForegroundColor Red
    if ($_.Exception.Response) {
        $reader = New-Object System.IO.StreamReader($_.Exception.Response.GetResponseStream())
        $responseBody = $reader.ReadToEnd()
        Write-Host "  Response Body: $responseBody" -ForegroundColor Red
    }
}

Write-Host "`n4. Checking Gateway Logs for Indexing Errors:" -ForegroundColor Yellow
Write-Host "=" * 60 -ForegroundColor Gray
docker logs fastapi-mcp-gateway --tail 30 2>&1 | Select-String -Pattern "index|Index|INDEX|error|Error|ERROR|500" -Context 2

Write-Host "`n5. Checking Neo4j Connection:" -ForegroundColor Yellow
Write-Host "=" * 60 -ForegroundColor Gray
try {
    docker exec fastapi-mcp-neo4j cypher-shell -u neo4j -p fastapimcp123 "RETURN 1 as test" 2>&1
    Write-Host "  [OK] Neo4j is accessible" -ForegroundColor Green
} catch {
    Write-Host "  [FAIL] Neo4j connection test failed" -ForegroundColor Red
}
