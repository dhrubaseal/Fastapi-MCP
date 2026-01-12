# FastAPI MCP Multi-Agent System

A production-ready multi-agent system that uses the Model Context Protocol (MCP) to analyze and answer questions about the FastAPI codebase. The system consists of specialized agents working together through a central orchestrator.

## Architecture

```
User Query
    ↓
[FastAPI Gateway]
    ↓
[Orchestrator Agent]
    ↓
    +---> [Indexer Agent] ----+
    |                         |
    +---> [Graph Query Agent] +---> [Neo4j]
    |                         |
    +---> [Code Analyst Agent]+
    ↓
[Response Synthesis]
    ↓
User Response
```

## Components

### Agents

1. **Orchestrator Agent** (Port 8001) - Central coordinator for routing queries and synthesizing responses
2. **Indexer Agent** (Port 8002) - Repository parsing and knowledge graph population
3. **Graph Query Agent** (Port 8003) - Knowledge graph traversal and relationship queries
4. **Code Analyst Agent** (Port 8004) - Deep code analysis and pattern detection

### Infrastructure

- **Neo4j** - Knowledge graph database
- **Redis** - Conversation memory and caching
- **FastAPI Gateway** (Port 8000) - External API interface

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.11+ (for local development)
- Anthropic API Key

### Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd fastapi-mcp-chat  # or your directory name
   ```

2. **Configure environment**
   ```bash
   cp env_example.sh .env
   # Edit .env and add your ANTHROPIC_API_KEY
   ```

3. **Start services**
   ```bash
   docker-compose up -d
   ```

4. **Wait for services to be healthy** (30-60 seconds)
   ```bash
   docker-compose ps
   ```

5. **Index FastAPI repository**
   ```bash
   curl -X POST http://localhost:8000/api/index \
     -H 'Content-Type: application/json' \
     -d '{"repository_url": "https://github.com/tiangolo/fastapi.git"}'
   ```

6. **Query the system**
   ```bash
   curl -X POST http://localhost:8000/api/chat \
     -H 'Content-Type: application/json' \
     -d '{"message": "What is the FastAPI class?"}'
   ```

## Documentation

- **[Usage Guide](USAGE.md)** - Complete guide on how to use the application with examples
- **[Quick Start Guide](QUICKSTART.md)** - Quick setup and getting started
- **API Documentation** - Interactive docs at http://localhost:8000/docs

## API Endpoints

### Chat

- `POST /api/chat` - Send message and receive response
- `GET /api/chat/history/{session_id}` - Get chat history
- `DELETE /api/chat/history/{session_id}` - Delete chat history

### Indexing

- `POST /api/index` - Trigger repository indexing
- `GET /api/index/status/{job_id}` - Get indexing job status

### Health & Statistics

- `GET /api/agents/health` - Health check for all agents
- `GET /api/graph/statistics` - Knowledge graph statistics
- `GET /health` - Gateway health check

### WebSocket

- `WS /ws/chat` - Real-time streaming chat

## Development

### Local Setup

1. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**
   ```bash
   # Using pyproject.toml (recommended)
   pip install -e ".[dev]"
   
   # OR using requirements files
   pip install -r requirements.txt          # Production dependencies
   pip install -r requirements-dev.txt      # Include dev dependencies
   ```

3. **Start infrastructure**
   ```bash
   docker-compose up -d neo4j redis
   ```

4. **Run agents** (in separate terminals)
   ```bash
   python -m agents.orchestrator.server
   python -m agents.indexer.server
   python -m agents.graph_query.server
   python -m agents.code_analyst.server
   ```

5. **Run gateway**
   ```bash
   python -m gateway.main
   ```

### Testing

```bash
pytest tests/
```

### Code Quality

```bash
# Format code
black .

# Lint
ruff check .

# Type check
mypy .
```

## Configuration

All configuration is managed through environment variables. See `env_example.sh` for available options.

### Key Variables

- `ANTHROPIC_API_KEY` - Required for AI-powered analysis
- `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` - Neo4j connection
- `REDIS_URL` - Redis connection
- `LOG_LEVEL` - Logging level (DEBUG, INFO, WARNING, ERROR)

## Architecture Details

### Knowledge Graph Schema

- **Nodes**: Module, Class, Function, Method, Parameter, Decorator, Import, Docstring, File
- **Relationships**: CONTAINS, IMPORTS, INHERITS_FROM, CALLS, DECORATED_BY, HAS_PARAMETER, DOCUMENTED_BY, DEPENDS_ON

### Agent Communication

Each agent exposes HTTP endpoints that wrap MCP tools:
- `POST /mcp/call_tool` - Execute an MCP tool
- `GET /mcp/tools` - List available tools
- `GET /health` - Health check

### Conversation Memory

Redis stores conversation context with:
- Session history
- Agent response cache
- Query routing decisions
- User preferences

## Sample Queries

**Simple queries:**
- "What is the FastAPI class?"
- "Show me the docstring for the Depends function"

**Medium complexity:**
- "How does FastAPI handle request validation?"
- "What classes inherit from APIRouter?"

**Complex queries:**
- "Explain the complete lifecycle of a FastAPI request"
- "How does dependency injection work and show me examples from the codebase"
- "Compare how Path and Query parameters are implemented"

## Troubleshooting

### Services won't start

1. Check Docker logs: `docker-compose logs <service-name>`
2. Verify environment variables are set correctly
3. Ensure ports are not in use
4. Check Neo4j and Redis are healthy: `docker-compose ps`

### Indexing fails

1. Check repository URL is accessible
2. Verify Git is installed in the indexer container
3. Check Neo4j connectivity
4. Review indexer logs: `docker-compose logs indexer`

### Agent communication errors

1. Verify agent URLs in gateway configuration
2. Check agent health: `curl http://localhost:800X/health`
3. Review agent logs for errors
4. Ensure network connectivity between services

## License

MIT

## Contributing

See CONTRIBUTING.md for guidelines.

## Support

For issues and questions, please open an issue on GitHub.
