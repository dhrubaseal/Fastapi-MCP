# Check Neo4j logs and diagnose issues

Write-Host "Checking Neo4j container status..." -ForegroundColor Cyan
docker ps -a --filter "name=fastapi-mcp-neo4j" --format "table {{.Names}}\t{{.Status}}\t{{.State}}"

Write-Host "`nNeo4j Logs (last 50 lines):" -ForegroundColor Cyan
Write-Host "=" * 60 -ForegroundColor Gray
docker logs fastapi-mcp-neo4j --tail 50

Write-Host "`nChecking Neo4j health..." -ForegroundColor Cyan
$health = docker inspect fastapi-mcp-neo4j --format='{{.State.Health.Status}}'
Write-Host "Health Status: $health" -ForegroundColor $(if ($health -eq "healthy") { "Green" } else { "Red" })

if ($health -ne "healthy") {
    Write-Host "`nTroubleshooting steps:" -ForegroundColor Yellow
    Write-Host "1. Check if Neo4j needs more time to start (can take 1-2 minutes)" -ForegroundColor Gray
    Write-Host "2. Check Docker Desktop has enough resources allocated" -ForegroundColor Gray
    Write-Host "3. Try restarting Neo4j: docker restart fastapi-mcp-neo4j" -ForegroundColor Gray
    Write-Host "4. Check if ports 7474 and 7687 are already in use" -ForegroundColor Gray
}
