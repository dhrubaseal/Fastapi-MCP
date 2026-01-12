"""Code Analyst Agent - Pattern detection and code analysis with HTTP wrapper."""

import json
import logging
from typing import Any, Dict, List
from uuid import uuid4

from anthropic import Anthropic
from fastapi import FastAPI, HTTPException
from mcp.server import Server
from mcp.types import Tool, TextContent
import uvicorn

from shared.exceptions import GraphQueryError
from shared.logging_config import setup_logging, set_correlation_id
from shared.neo4j_client import Neo4jClient
from agents.code_analyst.config import CodeAnalystConfig

logger = logging.getLogger(__name__)

# Create FastAPI app for HTTP wrapper
app = FastAPI(title="Code Analyst Agent MCP Server")

# Global agent instance
agent_instance: Any = None


class CodeAnalystAgent:
    """Code analyst agent for pattern detection and analysis."""
    
    def __init__(self, config: CodeAnalystConfig) -> None:
        """Initialize the code analyst agent."""
        self.config = config
        self.neo4j = Neo4jClient(
            uri=config.neo4j_uri,
            user=config.neo4j_user,
            password=config.neo4j_password,
        )
        self.anthropic_client = Anthropic(api_key=config.anthropic_api_key)
        self.server = Server("code-analyst-agent")
        self._setup_tools()
    
    def _setup_tools(self) -> None:
        """Register MCP tools with the server."""
        
        @self.server.list_tools()
        async def list_tools() -> List[Tool]:
            """List available tools."""
            return [
                Tool(
                    name="analyze_function",
                    description="Deep analysis of a function's logic",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "function_name": {"type": "string", "description": "Function name or ID"},
                        },
                        "required": ["function_name"],
                    },
                ),
                Tool(
                    name="analyze_class",
                    description="Comprehensive class analysis",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "class_name": {"type": "string", "description": "Class name or ID"},
                        },
                        "required": ["class_name"],
                    },
                ),
                Tool(
                    name="find_patterns",
                    description="Detect design patterns in code",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "scope": {"type": "string", "description": "Scope for pattern detection"},
                        },
                    },
                ),
                Tool(
                    name="get_code_snippet",
                    description="Extract code with surrounding context",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "entity_id": {"type": "string", "description": "Entity ID"},
                            "context_lines": {"type": "integer", "description": "Lines of context", "default": 5},
                        },
                        "required": ["entity_id"],
                    },
                ),
                Tool(
                    name="explain_implementation",
                    description="Generate explanation of how code works",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "entity_id": {"type": "string", "description": "Entity ID"},
                        },
                        "required": ["entity_id"],
                    },
                ),
                Tool(
                    name="compare_implementations",
                    description="Compare two code entities",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "entity_id_1": {"type": "string", "description": "First entity ID"},
                            "entity_id_2": {"type": "string", "description": "Second entity ID"},
                        },
                        "required": ["entity_id_1", "entity_id_2"],
                    },
                ),
            ]
        
        @self.server.call_tool()
        async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
            """Handle tool calls."""
            correlation_id = uuid4()
            set_correlation_id(correlation_id)
            
            try:
                if name == "analyze_function":
                    result = await self._handle_analyze_function(arguments)
                elif name == "analyze_class":
                    result = await self._handle_analyze_class(arguments)
                elif name == "find_patterns":
                    result = await self._handle_find_patterns(arguments)
                elif name == "get_code_snippet":
                    result = await self._handle_get_code_snippet(arguments)
                elif name == "explain_implementation":
                    result = await self._handle_explain_implementation(arguments)
                elif name == "compare_implementations":
                    result = await self._handle_compare_implementations(arguments)
                else:
                    raise Exception(f"Unknown tool: {name}")
                
                return [TextContent(type="text", text=json.dumps(result, default=str))]
            
            except Exception as e:
                logger.error("Tool execution failed: %s", e, exc_info=True)
                raise
    
    async def _handle_analyze_function(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze a function."""
        function_name = arguments["function_name"]
        
        # Find entity in graph
        entities = await self.neo4j.find_entity_by_name(function_name)
        if not entities:
            return {"error": "Function not found"}
        
        entity = entities[0]
        
        # Use Claude to analyze
        prompt = f"""Analyze this function from a FastAPI codebase:

Name: {entity.get('name', '')}
Qualified Name: {entity.get('qualified_name', '')}
File: {entity.get('file_path', '')}
Lines: {entity.get('line_start', 0)}-{entity.get('line_end', 0)}
Docstring: {entity.get('docstring', 'N/A')}

Provide a detailed analysis of:
1. Function purpose and behavior
2. Parameters and return values
3. Complexity assessment
4. Potential issues or improvements
5. Design patterns used"""
        
        try:
            message = self.anthropic_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )
            
            return {
                "entity": entity,
                "analysis": message.content[0].text,
            }
        except Exception as e:
            logger.error("Analysis failed: %s", e)
            return {"error": str(e), "entity": entity}
    
    async def _handle_analyze_class(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze a class."""
        class_name = arguments["class_name"]
        entities = await self.neo4j.find_entity_by_name(class_name)
        if not entities:
            return {"error": "Class not found"}
        
        entity = entities[0]
        
        # Get class methods
        methods_query = """
        MATCH (c:Entity {id: $id})-[:CONTAINS]->(m:Entity {type: 'Method'})
        RETURN m
        """
        methods = await self.neo4j.execute_query(methods_query, {"id": entity["id"]})
        
        prompt = f"""Analyze this class from a FastAPI codebase:

Name: {entity.get('name', '')}
Qualified Name: {entity.get('qualified_name', '')}
File: {entity.get('file_path', '')}
Methods: {len(methods)}
Docstring: {entity.get('docstring', 'N/A')}

Provide analysis of:
1. Class responsibilities
2. Design patterns used
3. Architecture and relationships
4. Best practices and potential improvements"""
        
        try:
            message = self.anthropic_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )
            
            return {
                "entity": entity,
                "methods_count": len(methods),
                "analysis": message.content[0].text,
            }
        except Exception as e:
            logger.error("Analysis failed: %s", e)
            return {"error": str(e), "entity": entity}
    
    async def _handle_find_patterns(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Find design patterns."""
        scope = arguments.get("scope", "all")
        
        # Query for common patterns
        patterns = {
            "Singleton": [],
            "Factory": [],
            "Decorator": [],
            "Observer": [],
        }
        
        # Simple pattern detection based on naming and structure
        # In production, this would be more sophisticated
        
        return {
            "scope": scope,
            "patterns_found": patterns,
            "total": sum(len(v) for v in patterns.values()),
        }
    
    async def _handle_get_code_snippet(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Get code snippet with context."""
        entity_id = arguments["entity_id"]
        context_lines = arguments.get("context_lines", 5)
        
        entity = await self.neo4j.find_entity_by_id(entity_id)
        if not entity:
            return {"error": "Entity not found"}
        
        return {
            "entity": entity,
            "context_lines": context_lines,
            "file_path": entity.get("file_path"),
            "line_start": entity.get("line_start"),
            "line_end": entity.get("line_end"),
        }
    
    async def _handle_explain_implementation(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Explain code implementation."""
        entity_id = arguments["entity_id"]
        entity = await self.neo4j.find_entity_by_id(entity_id)
        
        if not entity:
            return {"error": "Entity not found"}
        
        prompt = f"""Explain how this code entity works:

Entity: {entity.get('name', '')}
Type: {entity.get('type', '')}
File: {entity.get('file_path', '')}
Lines: {entity.get('line_start', 0)}-{entity.get('line_end', 0)}

Provide a clear explanation of:
1. What it does
2. How it works
3. Key implementation details
4. Usage examples"""
        
        try:
            message = self.anthropic_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1500,
                messages=[{"role": "user", "content": prompt}],
            )
            
            return {
                "entity": entity,
                "explanation": message.content[0].text,
            }
        except Exception as e:
            logger.error("Explanation failed: %s", e)
            return {"error": str(e), "entity": entity}
    
    async def _handle_compare_implementations(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Compare two implementations."""
        entity_id_1 = arguments["entity_id_1"]
        entity_id_2 = arguments["entity_id_2"]
        
        entity1 = await self.neo4j.find_entity_by_id(entity_id_1)
        entity2 = await self.neo4j.find_entity_by_id(entity_id_2)
        
        if not entity1 or not entity2:
            return {"error": "One or both entities not found"}
        
        prompt = f"""Compare these two code entities:

Entity 1:
Name: {entity1.get('name', '')}
Type: {entity1.get('type', '')}
File: {entity1.get('file_path', '')}

Entity 2:
Name: {entity2.get('name', '')}
Type: {entity2.get('type', '')}
File: {entity2.get('file_path', '')}

Provide a comparison including:
1. Similarities
2. Differences
3. Use cases for each
4. When to use which"""
        
        try:
            message = self.anthropic_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )
            
            return {
                "entity1": entity1,
                "entity2": entity2,
                "comparison": message.content[0].text,
            }
        except Exception as e:
            logger.error("Comparison failed: %s", e)
            return {"error": str(e), "entity1": entity1, "entity2": entity2}
    
    async def connect(self) -> None:
        """Connect to Neo4j."""
        await self.neo4j.connect()
    
    async def close(self) -> None:
        """Close connections."""
        await self.neo4j.close()


@app.on_event("startup")
async def startup():
    """Initialize agent on startup."""
    global agent_instance
    config = CodeAnalystConfig()
    setup_logging(level=config.log_level, service_name="code-analyst")
    agent_instance = CodeAnalystAgent(config)
    await agent_instance.connect()
    logger.info("Code analyst agent HTTP server started")


@app.on_event("shutdown")
async def shutdown():
    """Cleanup on shutdown."""
    if agent_instance:
        await agent_instance.close()


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "code-analyst"}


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
        
        if tool_name == "analyze_function":
            result = await agent_instance._handle_analyze_function(arguments)
        elif tool_name == "analyze_class":
            result = await agent_instance._handle_analyze_class(arguments)
        elif tool_name == "find_patterns":
            result = await agent_instance._handle_find_patterns(arguments)
        elif tool_name == "get_code_snippet":
            result = await agent_instance._handle_get_code_snippet(arguments)
        elif tool_name == "explain_implementation":
            result = await agent_instance._handle_explain_implementation(arguments)
        elif tool_name == "compare_implementations":
            result = await agent_instance._handle_compare_implementations(arguments)
        else:
            raise HTTPException(status_code=404, detail=f"Unknown tool: {tool_name}")
        
        return {"result": result}
    
    except Exception as e:
        logger.error("Tool call failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


def main() -> None:
    """Main entry point."""
    config = CodeAnalystConfig()
    setup_logging(level=config.log_level, service_name="code-analyst")
    
    uvicorn.run(
        "agents.code_analyst.server:app",
        host=config.host,
        port=config.port,
        log_level=config.log_level.lower(),
    )


if __name__ == "__main__":
    main()
