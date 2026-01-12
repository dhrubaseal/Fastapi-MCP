# Usage Guide - FastAPI MCP Multi-Agent System

Complete guide on how to use the FastAPI MCP Multi-Agent System for codebase analysis and querying.

## Table of Contents

1. [Quick Start](#quick-start)
2. [API Documentation](#api-documentation)
3. [Common Workflows](#common-workflows)
4. [Example Queries](#example-queries)
5. [PowerShell Examples](#powershell-examples)
6. [Python Examples](#python-examples)
7. [WebSocket Usage](#websocket-usage)
8. [Best Practices](#best-practices)
9. [Troubleshooting](#troubleshooting)

---

## Quick Start

### Prerequisites

- Application running (see README.md for setup)
- Access to `http://localhost:8000`
- (Optional) Anthropic API Key for AI-powered features

### Step 1: Verify Application is Running

```powershell
# Check gateway health
Invoke-RestMethod -Uri "http://localhost:8000/health"

# Check all agents health
Invoke-RestMethod -Uri "http://localhost:8000/api/agents/health"
```

Expected response:
```json
{
  "status": "healthy",
  "agents": {
    "orchestrator": {"status": "healthy", "latency_ms": 12},
    "indexer": {"status": "healthy", "latency_ms": 8},
    "graph_query": {"status": "healthy", "latency_ms": 15},
    "code_analyst": {"status": "healthy", "latency_ms": 10}
  }
}
```

### Step 2: Index a Repository

Before querying, you need to index a repository to build the knowledge graph:

```powershell
$indexRequest = @{
    repository_url = "https://github.com/tiangolo/fastapi.git"
    incremental = $false  # Optional: true for incremental updates
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://localhost:8000/api/index" `
    -Method POST `
    -ContentType "application/json" `
    -Body $indexRequest

Write-Host "Job ID: $($response.job_id)"
Write-Host "Status: $($response.status)"
```

**Check indexing status:**
```powershell
$jobId = "your-job-id-here"
$status = Invoke-RestMethod -Uri "http://localhost:8000/api/index/status/$jobId"
Write-Host "Status: $($status.status)"
Write-Host "Progress: $($status.progress_percentage)%"
Write-Host "Files processed: $($status.files_processed)/$($status.total_files)"
```

### Step 3: Query the System

```powershell
$chatRequest = @{
    message = "What is the FastAPI class?"
    session_id = $null  # Optional: omit for new session
    stream = $false     # Optional: true for streaming (WebSocket)
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://localhost:8000/api/chat" `
    -Method POST `
    -ContentType "application/json" `
    -Body $chatRequest

Write-Host $response.message
Write-Host "Session ID: $($response.session_id)"
```

---

## API Documentation

### Base URL

All API endpoints are available at: `http://localhost:8000`

### Interactive API Documentation

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

### Endpoints

#### 1. Health Check

**GET** `/health`

Check if the gateway is running.

**Response:**
```json
{
  "status": "healthy"
}
```

**Example:**
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/health"
```

---

#### 2. Chat Endpoint

**POST** `/api/chat`

Send a message and receive a response from the multi-agent system.

**Request Body:**
```json
{
  "message": "Your question here",
  "session_id": "optional-session-uuid",
  "stream": false
}
```

**Response:**
```json
{
  "message": "Response from the system",
  "session_id": "uuid",
  "agents_used": ["orchestrator", "graph_query", "code_analyst"],
  "execution_time_ms": 1234.56,
  "sources": [
    {
      "type": "code",
      "file": "fastapi/main.py",
      "line": 42,
      "content": "..."
    }
  ]
}
```

**Example:**
```powershell
$body = @{
    message = "What is the FastAPI class?"
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://localhost:8000/api/chat" `
    -Method POST `
    -ContentType "application/json" `
    -Body $body
```

---

#### 3. Get Chat History

**GET** `/api/chat/history/{session_id}`

Retrieve conversation history for a specific session.

**Response:**
```json
{
  "session_id": "uuid",
  "messages": [
    {
      "role": "user",
      "content": "What is FastAPI?",
      "timestamp": "2026-01-12T10:00:00Z"
    },
    {
      "role": "assistant",
      "content": "FastAPI is...",
      "timestamp": "2026-01-12T10:00:01Z"
    }
  ]
}
```

**Example:**
```powershell
$sessionId = "your-session-id"
$history = Invoke-RestMethod -Uri "http://localhost:8000/api/chat/history/$sessionId"
```

---

#### 4. Delete Chat History

**DELETE** `/api/chat/history/{session_id}`

Delete conversation history for a session.

**Example:**
```powershell
$sessionId = "your-session-id"
Invoke-RestMethod -Uri "http://localhost:8000/api/chat/history/$sessionId" `
    -Method DELETE
```

---

#### 5. Index Repository

**POST** `/api/index`

Trigger indexing of a Git repository.

**Request Body:**
```json
{
  "repository_url": "https://github.com/user/repo.git",
  "incremental": false
}
```

**Response:**
```json
{
  "job_id": "uuid",
  "status": "pending"
}
```

**Example:**
```powershell
$body = @{
    repository_url = "https://github.com/tiangolo/fastapi.git"
    incremental = $false
} | ConvertTo-Json

$response = Invoke-RestMethod -Uri "http://localhost:8000/api/index" `
    -Method POST `
    -ContentType "application/json" `
    -Body $body
```

---

#### 6. Get Indexing Status

**GET** `/api/index/status/{job_id}`

Get the status of an indexing job.

**Response:**
```json
{
  "job_id": "uuid",
  "status": "running",
  "progress_percentage": 45.6,
  "files_processed": 123,
  "total_files": 270,
  "entities_created": 1456,
  "relationships_created": 3421,
  "error": null
}
```

**Status values:**
- `pending` - Job is queued
- `running` - Job is in progress
- `completed` - Job finished successfully
- `failed` - Job encountered an error

**Example:**
```powershell
$jobId = "your-job-id"
$status = Invoke-RestMethod -Uri "http://localhost:8000/api/index/status/$jobId"
```

---

#### 7. Agents Health Check

**GET** `/api/agents/health`

Check the health status of all agents.

**Response:**
```json
{
  "status": "healthy",
  "agents": {
    "orchestrator": {
      "status": "healthy",
      "latency_ms": 12,
      "url": "http://orchestrator:8001"
    },
    "indexer": {
      "status": "healthy",
      "latency_ms": 8,
      "url": "http://indexer:8002"
    },
    "graph_query": {
      "status": "healthy",
      "latency_ms": 15,
      "url": "http://graph-query:8003"
    },
    "code_analyst": {
      "status": "healthy",
      "latency_ms": 10,
      "url": "http://code-analyst:8004"
    }
  }
}
```

**Example:**
```powershell
$health = Invoke-RestMethod -Uri "http://localhost:8000/api/agents/health"
$health.agents | Format-Table
```

---

#### 8. Graph Statistics

**GET** `/api/graph/statistics`

Get statistics about the knowledge graph.

**Response:**
```json
{
  "total_nodes": 5432,
  "total_relationships": 12345,
  "nodes_by_type": {
    "Module": 123,
    "Class": 456,
    "Function": 789,
    "Method": 2345,
    "File": 567
  },
  "relationships_by_type": {
    "CONTAINS": 3456,
    "IMPORTS": 2345,
    "INHERITS_FROM": 123,
    "CALLS": 4567,
    "HAS_PARAMETER": 1854
  }
}
```

**Example:**
```powershell
$stats = Invoke-RestMethod -Uri "http://localhost:8000/api/graph/statistics"
Write-Host "Total nodes: $($stats.total_nodes)"
Write-Host "Total relationships: $($stats.total_relationships)"
```

---

## Common Workflows

### Workflow 1: First-Time Setup

1. **Start the application** (see README.md)
2. **Verify health:**
   ```powershell
   Invoke-RestMethod -Uri "http://localhost:8000/health"
   ```
3. **Index a repository:**
   ```powershell
   $body = @{repository_url = "https://github.com/tiangolo/fastapi.git"} | ConvertTo-Json
   $job = Invoke-RestMethod -Uri "http://localhost:8000/api/index" -Method POST -ContentType "application/json" -Body $body
   ```
4. **Wait for indexing to complete:**
   ```powershell
   do {
       Start-Sleep -Seconds 5
       $status = Invoke-RestMethod -Uri "http://localhost:8000/api/index/status/$($job.job_id)"
       Write-Host "Progress: $($status.progress_percentage)%"
   } while ($status.status -eq "running")
   ```
5. **Start querying:**
   ```powershell
   $body = @{message = "What is FastAPI?"} | ConvertTo-Json
   Invoke-RestMethod -Uri "http://localhost:8000/api/chat" -Method POST -ContentType "application/json" -Body $body
   ```

### Workflow 2: Multi-Turn Conversation

1. **First message (creates new session):**
   ```powershell
   $body = @{message = "What is the FastAPI class?"} | ConvertTo-Json
   $response = Invoke-RestMethod -Uri "http://localhost:8000/api/chat" -Method POST -ContentType "application/json" -Body $body
   $sessionId = $response.session_id
   ```

2. **Follow-up questions (use session_id):**
   ```powershell
   $body = @{
       message = "What methods does it have?"
       session_id = $sessionId
   } | ConvertTo-Json
   $response = Invoke-RestMethod -Uri "http://localhost:8000/api/chat" -Method POST -ContentType "application/json" -Body $body
   ```

3. **Continue conversation:**
   ```powershell
   $body = @{
       message = "Show me an example of using it"
       session_id = $sessionId
   } | ConvertTo-Json
   $response = Invoke-RestMethod -Uri "http://localhost:8000/api/chat" -Method POST -ContentType "application/json" -Body $body
   ```

### Workflow 3: Incremental Indexing

Update an already indexed repository:

```powershell
$body = @{
    repository_url = "https://github.com/tiangolo/fastapi.git"
    incremental = $true
} | ConvertTo-Json

$job = Invoke-RestMethod -Uri "http://localhost:8000/api/index" `
    -Method POST `
    -ContentType "application/json" `
    -Body $body
```

---

## Example Queries

### Simple Lookup Queries

**Find a class:**
```
"What is the FastAPI class?"
```

**Find a function:**
```
"Show me the Depends function"
```

**Get docstring:**
```
"What is the docstring for the APIRouter class?"
```

### Relationship Queries

**Inheritance:**
```
"What classes inherit from APIRouter?"
```

**Dependencies:**
```
"What does FastAPI depend on?"
```

**Method discovery:**
```
"Find all methods in the FastAPI class"
```

**Call relationships:**
```
"What functions call the Depends function?"
```

### Code Analysis Queries

**Pattern detection:**
```
"How does FastAPI handle request validation?"
```

**Implementation details:**
```
"How is dependency injection implemented in FastAPI?"
```

**Comparison:**
```
"Compare how Path and Query parameters are implemented"
```

### Complex Synthesis Queries

**Lifecycle explanation:**
```
"Explain the complete lifecycle of a FastAPI request"
```

**Architecture:**
```
"How does the routing system work in FastAPI?"
```

**Best practices:**
```
"What are the best practices for using FastAPI decorators?"
```

---

## PowerShell Examples

### Complete Example Script

```powershell
# ============================================
# FastAPI MCP Multi-Agent System - Usage Example
# ============================================

$baseUrl = "http://localhost:8000"

# 1. Health Check
Write-Host "`n=== Health Check ===" -ForegroundColor Cyan
try {
    $health = Invoke-RestMethod -Uri "$baseUrl/health"
    Write-Host "Gateway Status: $($health.status)" -ForegroundColor Green
} catch {
    Write-Host "Error: Gateway not available" -ForegroundColor Red
    exit 1
}

# 2. Check Agents Health
Write-Host "`n=== Agents Health ===" -ForegroundColor Cyan
$agentsHealth = Invoke-RestMethod -Uri "$baseUrl/api/agents/health"
foreach ($agent in $agentsHealth.agents.PSObject.Properties) {
    $status = $agent.Value.status
    $color = if ($status -eq "healthy") { "Green" } else { "Red" }
    Write-Host "$($agent.Name): $status ($($agent.Value.latency_ms)ms)" -ForegroundColor $color
}

# 3. Index Repository
Write-Host "`n=== Indexing Repository ===" -ForegroundColor Cyan
$indexBody = @{
    repository_url = "https://github.com/tiangolo/fastapi.git"
    incremental = $false
} | ConvertTo-Json

$indexResponse = Invoke-RestMethod -Uri "$baseUrl/api/index" `
    -Method POST `
    -ContentType "application/json" `
    -Body $indexBody

Write-Host "Job ID: $($indexResponse.job_id)" -ForegroundColor Yellow
Write-Host "Status: $($indexResponse.status)" -ForegroundColor Yellow

# 4. Monitor Indexing Progress
Write-Host "`n=== Monitoring Indexing ===" -ForegroundColor Cyan
$jobId = $indexResponse.job_id
do {
    Start-Sleep -Seconds 3
    $status = Invoke-RestMethod -Uri "$baseUrl/api/index/status/$jobId"
    Write-Host "Progress: $($status.progress_percentage)% - $($status.files_processed)/$($status.total_files) files" -ForegroundColor Yellow
} while ($status.status -eq "running")

if ($status.status -eq "completed") {
    Write-Host "Indexing completed successfully!" -ForegroundColor Green
    Write-Host "Entities created: $($status.entities_created)" -ForegroundColor Green
    Write-Host "Relationships created: $($status.relationships_created)" -ForegroundColor Green
} else {
    Write-Host "Indexing failed: $($status.error)" -ForegroundColor Red
    exit 1
}

# 5. Query the System
Write-Host "`n=== Querying System ===" -ForegroundColor Cyan
$queries = @(
    "What is the FastAPI class?",
    "What classes inherit from APIRouter?",
    "How does dependency injection work in FastAPI?"
)

$sessionId = $null
foreach ($query in $queries) {
    Write-Host "`nQuery: $query" -ForegroundColor Magenta
    
    $chatBody = @{
        message = $query
    }
    if ($sessionId) {
        $chatBody.session_id = $sessionId
    }
    
    $chatBody = $chatBody | ConvertTo-Json
    
    $response = Invoke-RestMethod -Uri "$baseUrl/api/chat" `
        -Method POST `
        -ContentType "application/json" `
        -Body $chatBody
    
    $sessionId = $response.session_id
    Write-Host "Response: $($response.message)" -ForegroundColor White
    Write-Host "Agents used: $($response.agents_used -join ', ')" -ForegroundColor Gray
    Write-Host "Execution time: $($response.execution_time_ms)ms" -ForegroundColor Gray
    
    Start-Sleep -Seconds 2
}

# 6. Get Graph Statistics
Write-Host "`n=== Graph Statistics ===" -ForegroundColor Cyan
$stats = Invoke-RestMethod -Uri "$baseUrl/api/graph/statistics"
Write-Host "Total nodes: $($stats.total_nodes)" -ForegroundColor Green
Write-Host "Total relationships: $($stats.total_relationships)" -ForegroundColor Green
Write-Host "`nNodes by type:" -ForegroundColor Yellow
$stats.nodes_by_type.PSObject.Properties | Format-Table -AutoSize
```

### Function-Based Approach

```powershell
# Helper Functions
function Get-Health {
    param([string]$BaseUrl = "http://localhost:8000")
    Invoke-RestMethod -Uri "$BaseUrl/health"
}

function Start-Indexing {
    param(
        [string]$RepositoryUrl,
        [string]$BaseUrl = "http://localhost:8000",
        [switch]$Incremental
    )
    $body = @{
        repository_url = $RepositoryUrl
        incremental = $Incremental.IsPresent
    } | ConvertTo-Json
    
    Invoke-RestMethod -Uri "$BaseUrl/api/index" `
        -Method POST `
        -ContentType "application/json" `
        -Body $body
}

function Get-IndexingStatus {
    param(
        [string]$JobId,
        [string]$BaseUrl = "http://localhost:8000"
    )
    Invoke-RestMethod -Uri "$BaseUrl/api/index/status/$JobId"
}

function Send-ChatMessage {
    param(
        [string]$Message,
        [string]$SessionId = $null,
        [string]$BaseUrl = "http://localhost:8000"
    )
    $body = @{ message = $Message }
    if ($SessionId) {
        $body.session_id = $SessionId
    }
    $body = $body | ConvertTo-Json
    
    Invoke-RestMethod -Uri "$BaseUrl/api/chat" `
        -Method POST `
        -ContentType "application/json" `
        -Body $body
}

# Usage
$health = Get-Health
$job = Start-Indexing -RepositoryUrl "https://github.com/tiangolo/fastapi.git"
$response = Send-ChatMessage -Message "What is FastAPI?"
```

---

## Python Examples

### Basic Usage

```python
import requests
import time

BASE_URL = "http://localhost:8000"

# Health check
response = requests.get(f"{BASE_URL}/health")
print(f"Status: {response.json()['status']}")

# Index repository
index_response = requests.post(
    f"{BASE_URL}/api/index",
    json={
        "repository_url": "https://github.com/tiangolo/fastapi.git",
        "incremental": False
    }
)
job_id = index_response.json()["job_id"]
print(f"Job ID: {job_id}")

# Monitor indexing
while True:
    status = requests.get(f"{BASE_URL}/api/index/status/{job_id}").json()
    print(f"Progress: {status['progress_percentage']}%")
    if status["status"] != "running":
        break
    time.sleep(3)

# Query system
chat_response = requests.post(
    f"{BASE_URL}/api/chat",
    json={"message": "What is the FastAPI class?"}
)
print(chat_response.json()["message"])
```

### Class-Based Client

```python
import requests
from typing import Optional, Dict, Any
import time

class FastAPIMCPClient:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.session_id: Optional[str] = None
    
    def health_check(self) -> Dict[str, Any]:
        """Check gateway health."""
        response = requests.get(f"{self.base_url}/health")
        return response.json()
    
    def index_repository(
        self, 
        repository_url: str, 
        incremental: bool = False
    ) -> Dict[str, Any]:
        """Index a repository."""
        response = requests.post(
            f"{self.base_url}/api/index",
            json={
                "repository_url": repository_url,
                "incremental": incremental
            }
        )
        return response.json()
    
    def get_indexing_status(self, job_id: str) -> Dict[str, Any]:
        """Get indexing job status."""
        response = requests.get(
            f"{self.base_url}/api/index/status/{job_id}"
        )
        return response.json()
    
    def wait_for_indexing(
        self, 
        job_id: str, 
        check_interval: int = 3
    ) -> Dict[str, Any]:
        """Wait for indexing to complete."""
        while True:
            status = self.get_indexing_status(job_id)
            if status["status"] != "running":
                return status
            time.sleep(check_interval)
    
    def chat(
        self, 
        message: str, 
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send a chat message."""
        body = {"message": message}
        if session_id or self.session_id:
            body["session_id"] = session_id or self.session_id
        
        response = requests.post(
            f"{self.base_url}/api/chat",
            json=body
        )
        result = response.json()
        self.session_id = result.get("session_id")
        return result
    
    def get_chat_history(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        """Get chat history."""
        sid = session_id or self.session_id
        if not sid:
            raise ValueError("No session ID available")
        
        response = requests.get(
            f"{self.base_url}/api/chat/history/{sid}"
        )
        return response.json()
    
    def get_graph_statistics(self) -> Dict[str, Any]:
        """Get knowledge graph statistics."""
        response = requests.get(f"{self.base_url}/api/graph/statistics")
        return response.json()

# Usage
client = FastAPIMCPClient()

# Index repository
job = client.index_repository("https://github.com/tiangolo/fastapi.git")
status = client.wait_for_indexing(job["job_id"])

# Query
response = client.chat("What is FastAPI?")
print(response["message"])

# Follow-up
response = client.chat("What methods does it have?")
print(response["message"])
```

---

## WebSocket Usage

For real-time streaming responses, use WebSocket:

### Python WebSocket Example

```python
import asyncio
import websockets
import json

async def chat_stream(message: str, session_id: str = None):
    uri = "ws://localhost:8000/ws/chat"
    
    async with websockets.connect(uri) as websocket:
        # Send message
        payload = {"message": message}
        if session_id:
            payload["session_id"] = session_id
        
        await websocket.send(json.dumps(payload))
        
        # Receive streaming response
        while True:
            response = await websocket.recv()
            data = json.loads(response)
            
            if data.get("type") == "chunk":
                print(data["content"], end="", flush=True)
            elif data.get("type") == "done":
                print(f"\n\nSession ID: {data['session_id']}")
                break

# Usage
asyncio.run(chat_stream("What is FastAPI?"))
```

### JavaScript WebSocket Example

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/chat');

ws.onopen = () => {
    ws.send(JSON.stringify({
        message: "What is FastAPI?",
        session_id: null
    }));
};

ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.type === 'chunk') {
        process.stdout.write(data.content);
    } else if (data.type === 'done') {
        console.log('\n\nSession ID:', data.session_id);
        ws.close();
    }
};
```

---

## Best Practices

### 1. Session Management

- **Always use session_id for multi-turn conversations** to maintain context
- **Store session_id** between requests in your application
- **Delete old sessions** when no longer needed to free up memory

### 2. Indexing

- **Index before querying** - queries require indexed data
- **Use incremental indexing** for repositories that change frequently
- **Monitor indexing progress** for large repositories
- **Check indexing status** before assuming data is available

### 3. Query Optimization

- **Be specific** in your queries for better results
- **Use follow-up questions** instead of repeating context
- **Break complex questions** into simpler ones
- **Leverage session context** for related questions

### 4. Error Handling

Always handle potential errors:

```powershell
try {
    $response = Invoke-RestMethod -Uri "http://localhost:8000/api/chat" `
        -Method POST `
        -ContentType "application/json" `
        -Body $body
} catch {
    $errorDetails = $_.ErrorDetails.Message | ConvertFrom-Json
    Write-Host "Error: $($errorDetails.detail)" -ForegroundColor Red
}
```

### 5. Performance

- **Cache responses** when appropriate
- **Use WebSocket** for streaming when needed
- **Monitor execution times** to identify slow queries
- **Check agent health** before critical operations

---

## Troubleshooting

### Issue: "Gateway not responding"

**Solution:**
1. Check if services are running:
   ```powershell
   docker ps
   ```
2. Check gateway logs:
   ```powershell
   docker logs fastapi-mcp-gateway
   ```
3. Verify port 8000 is not in use:
   ```powershell
   netstat -ano | findstr :8000
   ```

### Issue: "Indexing fails"

**Possible causes:**
- Repository URL is invalid or inaccessible
- Git is not installed in the indexer container
- Neo4j connection issues

**Solution:**
1. Check indexer logs:
   ```powershell
   docker logs fastapi-mcp-indexer
   ```
2. Verify repository URL is accessible
3. Check Neo4j connectivity:
   ```powershell
   docker exec fastapi-mcp-neo4j cypher-shell -u neo4j -p fastapimcp123 "RETURN 1"
   ```

### Issue: "No response from agents"

**Solution:**
1. Check agent health:
   ```powershell
   Invoke-RestMethod -Uri "http://localhost:8000/api/agents/health"
   ```
2. Check individual agent logs:
   ```powershell
   docker logs fastapi-mcp-orchestrator
   docker logs fastapi-mcp-graph-query
   docker logs fastapi-mcp-code-analyst
   ```
3. Verify network connectivity between containers

### Issue: "Empty knowledge graph"

**Solution:**
1. Verify indexing completed successfully
2. Check graph statistics:
   ```powershell
   Invoke-RestMethod -Uri "http://localhost:8000/api/graph/statistics"
   ```
3. Re-index the repository if needed

### Issue: "Session not found"

**Solution:**
- Sessions expire after a period of inactivity
- Create a new session by omitting `session_id`
- Check session TTL in configuration

### Issue: "Anthropic API errors"

**Solution:**
1. Verify `ANTHROPIC_API_KEY` is set in `.env` file
2. Check API key is valid and has credits
3. Review Anthropic API rate limits

---

## Additional Resources

- **API Documentation**: http://localhost:8000/docs
- **Project README**: See `README.md`
- **Quick Start Guide**: See `QUICKSTART.md`
- **Architecture Details**: See `README.md` Architecture section

---

## Support

For issues and questions:
1. Check the troubleshooting section above
2. Review application logs: `docker logs <service-name>`
3. Check the API documentation at http://localhost:8000/docs
4. Open an issue on GitHub

---

**Last Updated**: January 2026
