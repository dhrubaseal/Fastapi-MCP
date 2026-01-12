# Anthropic API Key for Claude integration
ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxx

# Neo4j Configuration
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=fastapimcp123

# Redis Configuration
REDIS_URL=redis://localhost:6379

# Logging Configuration
LOG_LEVEL=INFO

# Gateway Configuration
GATEWAY_PORT=8000
GATEWAY_HOST=0.0.0.0

# Agent URLs (for gateway)
ORCHESTRATOR_URL=http://localhost:8001
INDEXER_URL=http://localhost:8002
GRAPH_QUERY_URL=http://localhost:8003
CODE_ANALYST_URL=http://localhost:8004
SEARCH_URL=http://localhost:8005

# MCP Server Ports
ORCHESTRATOR_PORT=8001
INDEXER_PORT=8002
GRAPH_QUERY_PORT=8003
CODE_ANALYST_PORT=8004
SEARCH_PORT=8005

# Agent Timeouts (seconds)
AGENT_TIMEOUT=30
AGENT_MAX_RETRIES=3

# Conversation Memory TTL (seconds)
CONVERSATION_TTL=3600

# Repository Configuration
FASTAPI_REPO_URL=https://github.com/tiangolo/fastapi.git
REPO_CACHE_DIR=/tmp/repos

# Performance Configuration
MAX_CONCURRENT_AGENTS=5
RESPONSE_CACHE_TTL=300

# Security
CORS_ORIGINS=http://localhost:3000,http://localhost:8000

# Environment
ENVIRONMENT=development

# Docker Compose Project Name (optional, defaults to directory name)
COMPOSE_PROJECT_NAME=fastapi-mcp-chat