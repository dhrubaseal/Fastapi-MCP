# Check all services status

Write-Host "=== Service Status Check ===" -ForegroundColor Cyan
Write-Host ""

# Check Neo4j health
Write-Host "Neo4j Status:" -ForegroundColor Yellow
$neo4jHealth = docker inspect fastapi-mcp-neo4j --format='{{.State.Health.Status}}' 2>$null
$neo4jStatus = docker inspect fastapi-mcp-neo4j --format='{{.State.Status}}' 2>$null
Write-Host "  Container: $neo4jStatus" -ForegroundColor $(if ($neo4jStatus -eq "running") { "Green" } else { "Red" })
if ($neo4jHealth) {
    Write-Host "  Health: $neo4jHealth" -ForegroundColor $(if ($neo4jHealth -eq "healthy") { "Green" } else { "Yellow" })
}

Write-Host "`nAll Services:" -ForegroundColor Yellow
docker-compose ps

Write-Host "`n=== Next Steps ===" -ForegroundColor Cyan
if ($neo4jStatus -eq "running") {
    Write-Host "Neo4j is running! Try starting all services:" -ForegroundColor Green
    Write-Host "  docker-compose up -d" -ForegroundColor White
    Write-Host "`nOr restart everything:" -ForegroundColor Yellow
    Write-Host "  docker-compose down" -ForegroundColor White
    Write-Host "  docker-compose up -d" -ForegroundColor White
} else {
    Write-Host "Neo4j is not running. Start it first:" -ForegroundColor Red
    Write-Host "  docker-compose up -d neo4j" -ForegroundColor White
}
