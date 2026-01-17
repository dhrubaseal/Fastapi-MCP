"""Orchestrator Agent - Central coordinator for multi-agent queries with HTTP wrapper."""

import asyncio
import json
import logging
from typing import Any, Dict, List
from uuid import UUID, uuid4

from anthropic import Anthropic
from fastapi import FastAPI, HTTPException
from mcp.server import Server
from mcp.types import Tool, TextContent
import uvicorn

from shared.exceptions import OrchestrationError
from shared.logging_config import setup_logging, set_correlation_id
from shared.memory import ConversationMemory
from shared.models import (
    Message,
    MessageRole,
    QueryAnalysis,
)
from agents.orchestrator.config import OrchestratorConfig
from agents.orchestrator.tools import (
    analyze_query_intent,
    determine_agent_routing,
    synthesize_agent_responses,
)

logger = logging.getLogger(__name__)

# Create FastAPI app for HTTP wrapper
app = FastAPI(title="Orchestrator Agent MCP Server")

# Global agent instance
agent_instance: Any = None


class OrchestratorAgent:
    """Orchestrator agent that coordinates multi-agent queries."""
    
    def __init__(self, config: OrchestratorConfig) -> None:
        """Initialize the orchestrator agent.
        
        Args:
            config: Orchestrator configuration
        """
        self.config = config
        self.memory = ConversationMemory(
            redis_url=config.redis_url,
            ttl_seconds=config.conversation_ttl,
        )
        self.anthropic_client = Anthropic(api_key=config.anthropic_api_key)
        self.server = Server("orchestrator-agent")
        self._setup_tools()
    
    def _setup_tools(self) -> None:
        """Register MCP tools with the server."""
        
        @self.server.list_tools()
        async def list_tools() -> List[Tool]:
            """List available tools."""
            return [
                Tool(
                    name="analyze_query",
                    description="Analyze user query to determine intent and extract entities",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "User query to analyze"},
                            "session_id": {"type": "string", "description": "Optional conversation session ID"},
                        },
                        "required": ["query"],
                    },
                ),
                Tool(
                    name="route_to_agents",
                    description="Determine which agents should handle the query",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "query_analysis": {"type": "object", "description": "Query analysis result"},
                        },
                        "required": ["query_analysis"],
                    },
                ),
                Tool(
                    name="get_conversation_context",
                    description="Retrieve conversation history and context",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "session_id": {"type": "string", "description": "Conversation session ID"},
                        },
                        "required": ["session_id"],
                    },
                ),
                Tool(
                    name="synthesize_response",
                    description="Combine multiple agent outputs into coherent response",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Original user query"},
                            "agent_responses": {"type": "array", "description": "List of agent responses"},
                        },
                        "required": ["query", "agent_responses"],
                    },
                ),
                Tool(
                    name="orchestrate_query",
                    description="Full orchestration: analyze, route, execute, and synthesize",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "User query"},
                            "session_id": {"type": "string", "description": "Optional session ID"},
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
                if name == "analyze_query":
                    result = await self._handle_analyze_query(arguments)
                elif name == "route_to_agents":
                    result = await self._handle_route_to_agents(arguments)
                elif name == "get_conversation_context":
                    result = await self._handle_get_context(arguments)
                elif name == "synthesize_response":
                    result = await self._handle_synthesize_response(arguments)
                elif name == "orchestrate_query":
                    result = await self._handle_orchestrate_query(arguments)
                else:
                    raise OrchestrationError(f"Unknown tool: {name}")
                
                # Convert result to JSON string for TextContent
                if isinstance(result, (dict, list)):
                    result_text = json.dumps(result, default=str)
                else:
                    result_text = str(result)
                
                return [TextContent(type="text", text=result_text)]
            
            except Exception as e:
                logger.error("Tool execution failed: %s", e, exc_info=True)
                raise
    
    async def _handle_analyze_query(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze query intent and entities."""
        query = arguments["query"]
        session_id_str = arguments.get("session_id")
        
        context = None
        if session_id_str:
            try:
                session_id = UUID(session_id_str)
                context = await self.memory.get_session(session_id)
            except Exception as e:
                logger.warning("Could not retrieve context: %s", e)
        
        analysis = await analyze_query_intent(
            query=query,
            context=context,
            anthropic_client=self.anthropic_client,
        )
        
        return analysis.model_dump()
    
    async def _handle_route_to_agents(self, arguments: Dict[str, Any]) -> Dict[str, List[str]]:
        """Determine agent routing based on query analysis."""
        query_analysis = QueryAnalysis(**arguments["query_analysis"])
        routing = determine_agent_routing(query_analysis)
        return routing
    
    async def _handle_get_context(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Retrieve conversation context."""
        session_id = UUID(arguments["session_id"])
        context = await self.memory.get_session(session_id)
        return context.model_dump()
    
    async def _handle_synthesize_response(self, arguments: Dict[str, Any]) -> str:
        """Synthesize final response from agent outputs."""
        query = arguments["query"]
        agent_responses = arguments["agent_responses"]
        response = await synthesize_agent_responses(
            query=query,
            responses=agent_responses,
            anthropic_client=self.anthropic_client,
        )
        return response
    
    async def _handle_orchestrate_query(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Full query orchestration pipeline."""
        query = arguments["query"]
        session_id_str = arguments.get("session_id")
        
        if session_id_str:
            session_id = UUID(session_id_str)
            try:
                context = await self.memory.get_session(session_id)
            except Exception:
                context = await self.memory.create_session(session_id=session_id)
        else:
            context = await self.memory.create_session()
            session_id = context.session_id
        
        user_message = Message(role=MessageRole.USER, content=query)
        context.messages.append(user_message)
        
        try:
            analysis = await analyze_query_intent(
                query=query,
                context=context,
                anthropic_client=self.anthropic_client,
            )
            
            routing = determine_agent_routing(analysis)
            
            # TODO: Actually call other agents via HTTP
            # For now, create a basic response
            # Handle enum values - they might be enums or strings after serialization
            intent_str = analysis.intent.value if hasattr(analysis.intent, 'value') else str(analysis.intent)
            agents_list = []
            for a in analysis.required_agents:
                if hasattr(a, 'value'):
                    agents_list.append(a.value)
                else:
                    agents_list.append(str(a))
            
            response_text = (
                f"Query analyzed with intent: {intent_str}\n"
                f"Complexity: {analysis.complexity_score:.2f}\n"
                f"Agents to invoke: {', '.join(agents_list)}\n"
                f"Entities identified: {', '.join(analysis.entities)}"
            )
            
            assistant_message = Message(role=MessageRole.ASSISTANT, content=response_text)
            context.messages.append(assistant_message)
            context.last_query_intent = analysis.intent
            context.active_entities = analysis.entities
            await self.memory.update_session(context)
            
            # Convert agents to strings for storage
            agents_str = []
            for a in analysis.required_agents:
                if hasattr(a, 'value'):
                    agents_str.append(a.value)
                else:
                    agents_str.append(str(a))
            
            await self.memory.store_routing_decision(
                query=query,
                agents=agents_str,
            )
            
            return {
                "session_id": str(session_id),
                "response": response_text,
                "analysis": analysis.model_dump(),
                "routing": routing,
            }
        
        except Exception as e:
            logger.error("Orchestration failed: %s", e, exc_info=True)
            raise OrchestrationError(f"Query orchestration failed: {e}")
    
    async def connect(self) -> None:
        """Connect to external services."""
        await self.memory.connect()
    
    async def close(self) -> None:
        """Close connections."""
        await self.memory.close()


@app.on_event("startup")
async def startup():
    """Initialize agent on startup."""
    global agent_instance
    config = OrchestratorConfig()
    setup_logging(level=config.log_level, service_name="orchestrator")
    agent_instance = OrchestratorAgent(config)
    await agent_instance.connect()
    logger.info("Orchestrator agent HTTP server started")


@app.on_event("shutdown")
async def shutdown():
    """Cleanup on shutdown."""
    if agent_instance:
        await agent_instance.close()


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "orchestrator"}


@app.get("/mcp/tools")
async def list_tools():
    """List available MCP tools."""
    if not agent_instance:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    tools = await agent_instance.server.list_tools()
    return {"tools": [tool.model_dump() for tool in tools]}


@app.post("/mcp/call_tool")
async def call_tool(request: Dict[str, Any]):
    """Call an MCP tool via HTTP.
    
    Args:
        request: Request with 'tool' name and 'arguments' dict
    """
    if not agent_instance:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    tool_name = request.get("tool")
    arguments = request.get("arguments", {})
    
    if not tool_name:
        raise HTTPException(status_code=400, detail="Tool name required")
    
    try:
        correlation_id = uuid4()
        set_correlation_id(correlation_id)
        
        # Call the tool handler
        if tool_name == "analyze_query":
            result = await agent_instance._handle_analyze_query(arguments)
        elif tool_name == "route_to_agents":
            result = await agent_instance._handle_route_to_agents(arguments)
        elif tool_name == "get_conversation_context":
            result = await agent_instance._handle_get_context(arguments)
        elif tool_name == "synthesize_response":
            result = await agent_instance._handle_synthesize_response(arguments)
        elif tool_name == "orchestrate_query":
            result = await agent_instance._handle_orchestrate_query(arguments)
        else:
            raise HTTPException(status_code=404, detail=f"Unknown tool: {tool_name}")
        
        return {"result": result}
    
    except Exception as e:
        logger.error("Tool call failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


def main() -> None:
    """Main entry point."""
    config = OrchestratorConfig()
    setup_logging(level=config.log_level, service_name="orchestrator")
    
    uvicorn.run(
        "agents.orchestrator.server:app",
        host=config.host,
        port=config.port,
        log_level=config.log_level.lower(),
    )


if __name__ == "__main__":
    main()
