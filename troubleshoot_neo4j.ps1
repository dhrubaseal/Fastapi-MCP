# Troubleshoot Neo4j issues

Write-Host "=== Neo4j Troubleshooting ===" -ForegroundColor Cyan
Write-Host ""

# Check container status
Write-Host "1. Container Status:" -ForegroundColor Yellow
docker ps -a --filter "name=fastapi-mcp-neo4j"

Write-Host "`n2. Recent Logs:" -ForegroundColor Yellow
docker logs fastapi-mcp-neo4j --tail 30

Write-Host "`n3. Health Check Status:" -ForegroundColor Yellow
$health = docker inspect fastapi-mcp-neo4j --format='{{.State.Health.Status}}' 2>$null
if ($health) {
    Write-Host "   Status: $health" -ForegroundColor $(if ($health -eq "healthy") { "Green" } else { "Red" })
} else {
    Write-Host "   Health check not available yet" -ForegroundColor Yellow
}

Write-Host "`n4. Checking if ports are in use:" -ForegroundColor Yellow
$port7474 = netstat -ano | findstr ":7474"
$port7687 = netstat -ano | findstr ":7687"
if ($port7474) {
    Write-Host "   Port 7474 is in use:" -ForegroundColor Red
    Write-Host "   $port7474" -ForegroundColor Gray
} else {
    Write-Host "   Port 7474 is available" -ForegroundColor Green
}
if ($port7687) {
    Write-Host "   Port 7687 is in use:" -ForegroundColor Red
    Write-Host "   $port7687" -ForegroundColor Gray
} else {
    Write-Host "   Port 7687 is available" -ForegroundColor Green
}

Write-Host "`n5. Suggested Actions:" -ForegroundColor Yellow
Write-Host "   a) Restart Neo4j container:" -ForegroundColor Gray
Write-Host "      docker restart fastapi-mcp-neo4j" -ForegroundColor White
Write-Host "   b) Remove and recreate Neo4j:" -ForegroundColor Gray
Write-Host "      docker-compose stop neo4j" -ForegroundColor White
Write-Host "      docker-compose rm -f neo4j" -ForegroundColor White
Write-Host "      docker-compose up -d neo4j" -ForegroundColor White
Write-Host "   c) Check Docker Desktop resources:" -ForegroundColor Gray
Write-Host "      Ensure Docker Desktop has at least 4GB RAM allocated" -ForegroundColor White
Write-Host "   d) Wait longer - Neo4j can take 1-2 minutes to become healthy" -ForegroundColor Gray
