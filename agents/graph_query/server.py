"""Graph Query Agent - Knowledge graph traversal and queries with HTTP wrapper."""

import json
import logging
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from mcp.server import Server
from mcp.types import Tool, TextContent
import uvicorn

from shared.exceptions import GraphQueryError
from shared.logging_config import setup_logging, set_correlation_id
from shared.neo4j_client import Neo4jClient
from shared.models import EntityType, RelationshipType
from agents.graph_query.config import GraphQueryConfig

logger = logging.getLogger(__name__)

# Create FastAPI app for HTTP wrapper
app = FastAPI(title="Graph Query Agent MCP Server")

# Global agent instance
agent_instance: Any = None


class GraphQueryAgent:
    """Graph query agent for knowledge graph operations."""
    
    def __init__(self, config: GraphQueryConfig) -> None:
        """Initialize the graph query agent."""
        self.config = config
        self.neo4j = Neo4jClient(
            uri=config.neo4j_uri,
            user=config.neo4j_user,
            password=config.neo4j_password,
        )
        self.server = Server("graph-query-agent")
        self._setup_tools()
    
    def _setup_tools(self) -> None:
        """Register MCP tools with the server."""
        
        @self.server.list_tools()
        async def list_tools() -> List[Tool]:
            """List available tools."""
            return [
                Tool(
                    name="find_entity",
                    description="Find a code entity by name and optional type",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "name": {"type": "string", "description": "Entity name to search"},
                            "entity_type": {
                                "type": "string",
                                "description": "Optional entity type filter",
                                "enum": [t.value for t in EntityType],
                            },
                        },
                        "required": ["name"],
                    },
                ),
                Tool(
                    name="get_dependencies",
                    description="Find what an entity depends on",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "entity_id": {"type": "string", "description": "Entity ID or qualified name"},
                        },
                        "required": ["entity_id"],
                    },
                ),
                Tool(
                    name="get_dependents",
                    description="Find what depends on an entity",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "entity_id": {"type": "string", "description": "Entity ID or qualified name"},
                        },
                        "required": ["entity_id"],
                    },
                ),
                Tool(
                    name="trace_imports",
                    description="Trace the import chain for a module",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "module_name": {"type": "string", "description": "Module name to trace"},
                            "max_depth": {"type": "integer", "description": "Maximum depth to trace", "default": 5},
                        },
                        "required": ["module_name"],
                    },
                ),
                Tool(
                    name="find_related",
                    description="Find entities related by specific relationship type",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "entity_id": {"type": "string", "description": "Entity ID or qualified name"},
                            "relationship_type": {
                                "type": "string",
                                "description": "Type of relationship",
                                "enum": [t.value for t in RelationshipType],
                            },
                            "direction": {
                                "type": "string",
                                "description": "Direction: 'outgoing', 'incoming', or 'both'",
                                "enum": ["outgoing", "incoming", "both"],
                                "default": "both",
                            },
                        },
                        "required": ["entity_id", "relationship_type"],
                    },
                ),
                Tool(
                    name="execute_query",
                    description="Execute a custom Cypher query (with safety constraints)",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Cypher query to execute"},
                            "parameters": {"type": "object", "description": "Query parameters"},
                        },
                        "required": ["query"],
                    },
                ),
            ]
        
        @self.server.call_tool()
        async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
            """Handle tool calls."""
            correlation_id = uuid4()
            set_correlation_id(correlation_id)
            
            try:
                if name == "find_entity":
                    result = await self._handle_find_entity(arguments)
                elif name == "get_dependencies":
                    result = await self._handle_get_dependencies(arguments)
                elif name == "get_dependents":
                    result = await self._handle_get_dependents(arguments)
                elif name == "trace_imports":
                    result = await self._handle_trace_imports(arguments)
                elif name == "find_related":
                    result = await self._handle_find_related(arguments)
                elif name == "execute_query":
                    result = await self._handle_execute_query(arguments)
                else:
                    raise GraphQueryError(f"Unknown tool: {name}", "")
                
                return [TextContent(type="text", text=json.dumps(result, indent=2))]
            
            except Exception as e:
                logger.error("Tool execution failed: %s", e, exc_info=True)
                raise
    
    async def _handle_find_entity(self, arguments: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find entities by name."""
        name = arguments["name"]
        entity_type = arguments.get("entity_type")
        
        entity_type_enum = EntityType(entity_type) if entity_type else None
        entities = await self.neo4j.find_entity_by_name(name, entity_type_enum)
        logger.info("Found %d entities matching '%s'", len(entities), name)
        return entities
    
    async def _handle_get_dependencies(self, arguments: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get entity dependencies."""
        entity_id = arguments["entity_id"]
        entity = await self._resolve_entity(entity_id)
        if not entity:
            return []
        dependencies = await self.neo4j.get_dependencies(entity["id"])
        logger.info("Found %d dependencies for %s", len(dependencies), entity_id)
        return dependencies
    
    async def _handle_get_dependents(self, arguments: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get entities that depend on this entity."""
        entity_id = arguments["entity_id"]
        entity = await self._resolve_entity(entity_id)
        if not entity:
            return []
        dependents = await self.neo4j.get_dependents(entity["id"])
        logger.info("Found %d dependents for %s", len(dependents), entity_id)
        return dependents
    
    async def _handle_trace_imports(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Trace import chain for a module."""
        module_name = arguments["module_name"]
        max_depth = arguments.get("max_depth", 5)
        
        query = f"""
        MATCH path = (m:Entity {{name: $module_name, type: 'Module'}})-[:IMPORTS*1..{max_depth}]->(imported:Entity)
        RETURN path
        LIMIT 100
        """
        
        result = await self.neo4j.execute_query(query, {"module_name": module_name})
        import_tree = {"module": module_name, "imports": [str(record) for record in result]}
        logger.info("Traced imports for %s with depth %d", module_name, max_depth)
        return import_tree
    
    async def _handle_find_related(self, arguments: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find related entities by relationship type."""
        entity_id = arguments["entity_id"]
        relationship_type = arguments["relationship_type"]
        direction = arguments.get("direction", "both")
        
        entity = await self._resolve_entity(entity_id)
        if not entity:
            return []
        
        if direction == "outgoing":
            query = f"MATCH (e:Entity {{id: $entity_id}})-[r:{relationship_type}]->(related:Entity) RETURN related, type(r) as rel_type"
        elif direction == "incoming":
            query = f"MATCH (related:Entity)-[r:{relationship_type}]->(e:Entity {{id: $entity_id}}) RETURN related, type(r) as rel_type"
        else:
            query = f"MATCH (e:Entity {{id: $entity_id}})-[r:{relationship_type}]-(related:Entity) RETURN related, type(r) as rel_type"
        
        result = await self.neo4j.execute_query(query, {"entity_id": entity["id"]})
        logger.info("Found %d entities related to %s via %s", len(result), entity_id, relationship_type)
        return result
    
    async def _handle_execute_query(self, arguments: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Execute custom Cypher query with safety checks."""
        query = arguments["query"]
        parameters = arguments.get("parameters", {})
        
        query_upper = query.upper()
        forbidden_operations = ["DELETE", "DETACH DELETE", "REMOVE", "DROP", "CREATE CONSTRAINT", "DROP CONSTRAINT"]
        
        if any(op in query_upper for op in forbidden_operations):
            raise GraphQueryError(query, "Query contains forbidden operations (DELETE, DROP, etc.)")
        
        if "LIMIT" not in query_upper:
            query += " LIMIT 100"
        
        result = await self.neo4j.execute_query(query, parameters)
        logger.info("Executed custom query, returned %d results", len(result))
        return result
    
    async def _resolve_entity(self, entity_identifier: str) -> Optional[Dict[str, Any]]:
        """Resolve entity by ID or qualified name."""
        entity = await self.neo4j.find_entity_by_id(entity_identifier)
        if entity:
            return entity
        
        # Try by qualified name
        results = await self.neo4j.find_entity_by_name(entity_identifier)
        if results:
            return results[0]
        
        logger.warning("Entity not found: %s", entity_identifier)
        return None
    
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
    config = GraphQueryConfig()
    setup_logging(level=config.log_level, service_name="graph-query")
    agent_instance = GraphQueryAgent(config)
    await agent_instance.connect()
    logger.info("Graph query agent HTTP server started")


@app.on_event("shutdown")
async def shutdown():
    """Cleanup on shutdown."""
    if agent_instance:
        await agent_instance.close()


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "graph-query"}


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
        
        if tool_name == "find_entity":
            result = await agent_instance._handle_find_entity(arguments)
        elif tool_name == "get_dependencies":
            result = await agent_instance._handle_get_dependencies(arguments)
        elif tool_name == "get_dependents":
            result = await agent_instance._handle_get_dependents(arguments)
        elif tool_name == "trace_imports":
            result = await agent_instance._handle_trace_imports(arguments)
        elif tool_name == "find_related":
            result = await agent_instance._handle_find_related(arguments)
        elif tool_name == "execute_query":
            result = await agent_instance._handle_execute_query(arguments)
        else:
            raise HTTPException(status_code=404, detail=f"Unknown tool: {tool_name}")
        
        return {"result": result}
    
    except Exception as e:
        logger.error("Tool call failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


def main() -> None:
    """Main entry point."""
    config = GraphQueryConfig()
    setup_logging(level=config.log_level, service_name="graph-query")
    
    uvicorn.run(
        "agents.graph_query.server:app",
        host=config.host,
        port=config.port,
        log_level=config.log_level.lower(),
    )


if __name__ == "__main__":
    main()
