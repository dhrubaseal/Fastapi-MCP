"""Indexer Agent - Repository parsing and indexing with HTTP wrapper."""

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from mcp.server import Server
from mcp.types import Tool, TextContent
import uvicorn

from shared.exceptions import ParsingError, RepositoryCloneError
from shared.logging_config import setup_logging, set_correlation_id
from shared.neo4j_client import Neo4jClient
from shared.models import CodeEntity, IndexingJob, JobStatus, RelationshipType
from agents.indexer.config import IndexerConfig
from agents.indexer.parser import RepositoryParser
from agents.indexer.tools import IndexingJobManager

logger = logging.getLogger(__name__)

# Create FastAPI app for HTTP wrapper
app = FastAPI(title="Indexer Agent MCP Server")

# Global instances
agent_instance: Any = None
job_manager = IndexingJobManager()


class IndexerAgent:
    """Indexer agent for repository parsing and knowledge graph population."""
    
    def __init__(self, config: IndexerConfig) -> None:
        """Initialize the indexer agent."""
        self.config = config
        self.neo4j = Neo4jClient(
            uri=config.neo4j_uri,
            user=config.neo4j_user,
            password=config.neo4j_password,
        )
        self.parser = RepositoryParser(cache_dir=config.repo_cache_dir)
        self.server = Server("indexer-agent")
        self._setup_tools()
    
    def _setup_tools(self) -> None:
        """Register MCP tools with the server."""
        
        @self.server.list_tools()
        async def list_tools() -> List[Tool]:
            """List available tools."""
            return [
                Tool(
                    name="index_repository",
                    description="Index a repository into the knowledge graph",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "repository_url": {"type": "string", "description": "Repository URL"},
                            "incremental": {"type": "boolean", "description": "Incremental update", "default": False},
                        },
                        "required": ["repository_url"],
                    },
                ),
                Tool(
                    name="index_file",
                    description="Index a single file",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "file_path": {"type": "string", "description": "Path to file"},
                        },
                        "required": ["file_path"],
                    },
                ),
                Tool(
                    name="get_index_status",
                    description="Get indexing job status",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "job_id": {"type": "string", "description": "Job ID"},
                        },
                        "required": ["job_id"],
                    },
                ),
            ]
        
        @self.server.call_tool()
        async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
            """Handle tool calls."""
            correlation_id = uuid4()
            set_correlation_id(correlation_id)
            
            try:
                if name == "index_repository":
                    result = await self._handle_index_repository(arguments)
                elif name == "index_file":
                    result = await self._handle_index_file(arguments)
                elif name == "get_index_status":
                    result = await self._handle_get_index_status(arguments)
                else:
                    raise Exception(f"Unknown tool: {name}")
                
                return [TextContent(type="text", text=json.dumps(result, default=str))]
            
            except Exception as e:
                logger.error("Tool execution failed: %s", e, exc_info=True)
                raise
    
    async def _handle_index_repository(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Index a repository."""
        repository_url = arguments["repository_url"]
        incremental = arguments.get("incremental", False)
        
        # Create job
        job = IndexingJob(
            repository_url=repository_url,
            status=JobStatus.PENDING,
        )
        job_manager.add_job(job)
        
        # Start indexing in background
        asyncio.create_task(self._index_repository_task(job, incremental))
        
        # Handle status - it might be an enum or already a string
        status_value = job.status.value if hasattr(job.status, 'value') else str(job.status)
        
        return {
            "job_id": str(job.job_id),
            "status": status_value,
            "repository_url": repository_url,
        }
    
    async def _index_repository_task(self, job: IndexingJob, incremental: bool) -> None:
        """Background task to index repository."""
        try:
            job.status = JobStatus.RUNNING
            job.started_at = datetime.utcnow()
            job_manager.update_job(job)
            
            # Clone repository
            repo_path = await self.parser.clone_repository(job.repository_url)
            
            # Find Python files
            python_files = await self.parser.find_python_files(repo_path)
            job.total_files = len(python_files)
            
            # Process files in batches
            entities_batch = []
            relationships_batch = []
            
            for i, file_path in enumerate(python_files):
                try:
                    # Parse file
                    ast_data = await self.parser.parse_file(file_path)
                    
                    # Extract entities
                    entities = await self.parser.extract_entities(ast_data, str(file_path))
                    entities_batch.extend(entities)
                    
                    # Extract relationships
                    relationships = await self.parser.extract_relationships(ast_data, entities)
                    relationships_batch.extend(relationships)
                    
                    # Batch insert
                    if len(entities_batch) >= self.config.batch_size:
                        await self.neo4j.create_entities_batch([e.model_dump() for e in entities_batch])
                        await self.neo4j.create_relationships_batch(relationships_batch)
                        entities_batch = []
                        relationships_batch = []
                    
                    job.processed_files = i + 1
                    job.progress = job.processed_files / job.total_files if job.total_files > 0 else 0.0
                    job_manager.update_job(job)
                    
                except ParsingError as e:
                    logger.warning("Failed to parse file %s: %s", file_path, e)
                    continue
            
            # Insert remaining entities
            if entities_batch:
                await self.neo4j.create_entities_batch([e.model_dump() for e in entities_batch])
            if relationships_batch:
                await self.neo4j.create_relationships_batch(relationships_batch)
            
            job.status = JobStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            job.progress = 1.0
            job_manager.update_job(job)
            
        except Exception as e:
            logger.error("Indexing failed: %s", e, exc_info=True)
            job.status = JobStatus.FAILED
            job.error = str(e)
            job.completed_at = datetime.utcnow()
            job_manager.update_job(job)
    
    async def _handle_index_file(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Index a single file."""
        file_path = Path(arguments["file_path"])
        
        try:
            ast_data = await self.parser.parse_file(file_path)
            entities = await self.parser.extract_entities(ast_data, str(file_path))
            relationships = await self.parser.extract_relationships(ast_data, entities)
            
            await self.neo4j.create_entities_batch([e.model_dump() for e in entities])
            await self.neo4j.create_relationships_batch(relationships)
            
            return {
                "status": "completed",
                "entities_created": len(entities),
                "relationships_created": len(relationships),
            }
        
        except Exception as e:
            logger.error("File indexing failed: %s", e)
            raise
    
    async def _handle_get_index_status(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Get indexing job status."""
        job_id = arguments["job_id"]
        job = job_manager.get_job(job_id)
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        return job.model_dump()
    
    async def connect(self) -> None:
        """Connect to Neo4j."""
        await self.neo4j.connect()
        await self.neo4j.create_constraints()
    
    async def close(self) -> None:
        """Close connections."""
        await self.neo4j.close()


@app.on_event("startup")
async def startup():
    """Initialize agent on startup."""
    global agent_instance
    config = IndexerConfig()
    setup_logging(level=config.log_level, service_name="indexer")
    agent_instance = IndexerAgent(config)
    await agent_instance.connect()
    logger.info("Indexer agent HTTP server started")


@app.on_event("shutdown")
async def shutdown():
    """Cleanup on shutdown."""
    if agent_instance:
        await agent_instance.close()


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "indexer"}


@app.get("/mcp/tools")
async def list_tools():
    """List available MCP tools."""
    if not agent_instance:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    tools = await agent_instance.server.list_tools()
    return {"tools": [tool.model_dump() for tool in tools]}


@app.post("/mcp/call_tool")
async def call_tool(request: Dict[str, Any]):
    """Call an MCP tool via HTTP."""
    if not agent_instance:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    tool_name = request.get("tool")
    arguments = request.get("arguments", {})
    
    if not tool_name:
        raise HTTPException(status_code=400, detail="Tool name required")
    
    try:
        correlation_id = uuid4()
        set_correlation_id(correlation_id)
        
        if tool_name == "index_repository":
            result = await agent_instance._handle_index_repository(arguments)
        elif tool_name == "index_file":
            result = await agent_instance._handle_index_file(arguments)
        elif tool_name == "get_index_status":
            result = await agent_instance._handle_get_index_status(arguments)
        else:
            raise HTTPException(status_code=404, detail=f"Unknown tool: {tool_name}")
        
        return {"result": result}
    
    except Exception as e:
        logger.error("Tool call failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


def main() -> None:
    """Main entry point."""
    config = IndexerConfig()
    setup_logging(level=config.log_level, service_name="indexer")
    
    uvicorn.run(
        "agents.indexer.server:app",
        host=config.host,
        port=config.port,
        log_level=config.log_level.lower(),
    )


if __name__ == "__main__":
    main()
