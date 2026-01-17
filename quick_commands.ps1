# Quick PowerShell commands for Docker operations
# Note: PowerShell uses ; instead of && for command chaining

Write-Host "=== Quick Docker Commands ===" -ForegroundColor Cyan
Write-Host ""

# Check Neo4j logs
Write-Host "Checking Neo4j logs..." -ForegroundColor Yellow
docker logs fastapi-mcp-neo4j --tail 50

Write-Host "`n=== Container Status ===" -ForegroundColor Cyan
docker ps -a --filter "name=fastapi-mcp"

Write-Host "`n=== Health Status ===" -ForegroundColor Cyan
$containers = @("fastapi-mcp-neo4j", "fastapi-mcp-redis", "fastapi-mcp-orchestrator", "fastapi-mcp-indexer", "fastapi-mcp-graph-query", "fastapi-mcp-code-analyst", "fastapi-mcp-gateway")
foreach ($container in $containers) {
    $status = docker inspect $container --format='{{.State.Status}}' 2>$null
    $health = docker inspect $container --format='{{.State.Health.Status}}' 2>$null
    if ($status) {
        $color = if ($status -eq "running") { "Green" } else { "Red" }
        Write-Host "$container : $status" -ForegroundColor $color
        if ($health -and $health -ne "") {
            $healthColor = if ($health -eq "healthy") { "Green" } else { "Yellow" }
            Write-Host "  Health: $health" -ForegroundColor $healthColor
        }
    }
}
