# Quick Start Guide

## Prerequisites

To run the application, you need:

1. **Docker and Docker Compose** (recommended) OR
2. **Neo4j and Redis installed locally**

3. **Anthropic API Key** for AI-powered features

## Option 1: Using Docker Compose (Recommended)

### Step 1: Set up environment

```bash
# Create .env file from template
cp env_example.sh .env

# Edit .env and add your ANTHROPIC_API_KEY
# ANTHROPIC_API_KEY=your_key_here
```

### Step 2: Start all services

```bash
docker-compose up -d
```

This will start:
- Neo4j (port 7474, 7687)
- Redis (port 6379)
- Orchestrator Agent (port 8001)
- Indexer Agent (port 8002)
- Graph Query Agent (port 8003)
- Code Analyst Agent (port 8004)
- Gateway (port 8000)

### Step 3: Wait for services to be healthy

```bash
docker-compose ps
```

All services should show "healthy" status (this may take 30-60 seconds).

### Step 4: Test the application

```bash
# Health check
curl http://localhost:8000/health

# Check agent health
curl http://localhost:8000/api/agents/health

# Index a repository
curl -X POST http://localhost:8000/api/index \
  -H 'Content-Type: application/json' \
  -d '{"repository_url": "https://github.com/tiangolo/fastapi.git"}'

# Chat query
curl -X POST http://localhost:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message": "What is the FastAPI class?"}'
```

## Option 2: Local Development (Without Docker)

### Step 1: Install dependencies

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
.\venv\Scripts\Activate.ps1

# Activate (Linux/Mac)
source venv/bin/activate

# Install package
pip install -e .
```

### Step 2: Start Neo4j and Redis

**Neo4j:**
- Download and install from https://neo4j.com/download/
- Start Neo4j Desktop or Neo4j Community Edition
- Default connection: `bolt://localhost:7687`, user: `neo4j`, password: `fastapimcp123`

**Redis:**
- Install Redis: https://redis.io/download
- Start Redis server: `redis-server`
- Default connection: `redis://localhost:6379`

### Step 3: Set environment variables

Create `.env` file:
```bash
ANTHROPIC_API_KEY=your_key_here
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=fastapimcp123
REDIS_URL=redis://localhost:6379
LOG_LEVEL=INFO
```

### Step 4: Start services

**Terminal 1 - Orchestrator:**
```bash
python -m agents.orchestrator.server
```

**Terminal 2 - Indexer:**
```bash
python -m agents.indexer.server
```

**Terminal 3 - Graph Query:**
```bash
python -m agents.graph_query.server
```

**Terminal 4 - Code Analyst:**
```bash
python -m agents.code_analyst.server
```

**Terminal 5 - Gateway:**
```bash
python -m gateway.main
```

### Step 5: Test

```bash
curl http://localhost:8000/health
```

## Troubleshooting

### Services won't start

1. **Check logs:**
   ```bash
   docker-compose logs <service-name>
   ```

2. **Verify environment variables:**
   ```bash
   cat .env
   ```

3. **Check port availability:**
   ```bash
   # Windows
   netstat -ano | findstr :8000
   
   # Linux/Mac
   lsof -i :8000
   ```

### Connection errors

- **Neo4j connection failed:** Ensure Neo4j is running and accessible
  ```bash
  # Test Neo4j connection
  curl http://localhost:7474
  ```

- **Redis connection failed:** Ensure Redis is running
  ```bash
  # Test Redis connection
  redis-cli ping
  ```

### Missing Anthropic API Key

The application will work for most features but AI-powered analysis will fail. Set `ANTHROPIC_API_KEY` in your `.env` file.

## Next Steps

1. **Index a repository:**
   ```bash
   curl -X POST http://localhost:8000/api/index \
     -H 'Content-Type: application/json' \
     -d '{"repository_url": "https://github.com/tiangolo/fastapi.git"}'
   ```

2. **Query the system:**
   ```bash
   curl -X POST http://localhost:8000/api/chat \
     -H 'Content-Type: application/json' \
     -d '{"message": "What is the FastAPI class?"}'
   ```

3. **Explore the API:**
   - OpenAPI docs: http://localhost:8000/docs
   - Alternative docs: http://localhost:8000/redoc
