"""Chat API endpoints."""

import logging
import time
from uuid import UUID

from fastapi import APIRouter, HTTPException
import httpx

from shared.models import (
    AgentType,
    ChatRequest,
    ChatResponse,
    Message,
    MessageRole,
)
from shared.exceptions import SessionNotFoundError

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """Send a message and receive a response.
    
    Args:
        request: Chat request with message and optional session_id
        
    Returns:
        Chat response with answer and metadata
    """
    from gateway.main import memory
    from gateway.config import GatewayConfig
    config = GatewayConfig()
    
    start_time = time.time()
    
    try:
        # Get or create session
        if request.session_id:
            try:
                context = await memory.get_session(request.session_id)
                session_id = request.session_id
            except SessionNotFoundError:
                context = await memory.create_session(session_id=request.session_id)
                session_id = request.session_id
        else:
            context = await memory.create_session()
            session_id = context.session_id
        
        # Add user message to context
        user_message = Message(role=MessageRole.USER, content=request.message)
        await memory.add_message(session_id, user_message)
        
        # Call orchestrator agent
        orchestrator_url = config.orchestrator_url
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{orchestrator_url}/mcp/call_tool",
                json={
                    "tool": "orchestrate_query",
                    "arguments": {
                        "query": request.message,
                        "session_id": str(session_id),
                    },
                },
            )
            
            if response.status_code != 200:
                logger.error("Orchestrator call failed: %s", response.text)
                raise HTTPException(
                    status_code=500,
                    detail="Failed to process query",
                )
            
            response_data = response.json()
            # Extract result from {"result": {...}} wrapper
            result = response_data.get("result", response_data)
        
        # Extract response
        response_text = result.get("response", "I couldn't generate a response.")
        analysis = result.get("analysis", {})
        agents_used = analysis.get("required_agents", [])
        
        # Add assistant message to context
        assistant_message = Message(role=MessageRole.ASSISTANT, content=response_text)
        await memory.add_message(session_id, assistant_message)
        
        execution_time_ms = (time.time() - start_time) * 1000
        
        logger.info(
            "Query processed in %.2fms using %d agents",
            execution_time_ms,
            len(agents_used),
        )
        
        # Convert agent strings to AgentType enums, handling both string and enum values
        agent_types = []
        for agent in agents_used:
            if agent != "orchestrator":
                try:
                    # Handle both string and AgentType enum
                    if isinstance(agent, str):
                        agent_types.append(AgentType(agent))
                    else:
                        # Already an enum, get its value
                        agent_str = agent.value if hasattr(agent, 'value') else str(agent)
                        agent_types.append(AgentType(agent_str))
                except (ValueError, TypeError) as e:
                    logger.warning("Invalid agent type: %s, error: %s", agent, e)
        
        return ChatResponse(
            message=response_text,
            session_id=session_id,
            agents_used=agent_types,
            execution_time_ms=execution_time_ms,
            sources=[],
        )
    
    except Exception as e:
        logger.error("Chat request failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/chat/history/{session_id}")
async def get_chat_history(session_id: UUID):
    """Get chat history for a session.
    
    Args:
        session_id: Session UUID
        
    Returns:
        List of messages
    """
    from gateway.main import memory
    
    try:
        context = await memory.get_session(session_id)
        return {
            "session_id": str(session_id),
            "messages": [
                {
                    "role": msg.role.value if hasattr(msg.role, 'value') else str(msg.role),
                    "content": msg.content,
                    "timestamp": msg.timestamp.isoformat(),
                }
                for msg in context.messages
            ],
        }
    except SessionNotFoundError:
        raise HTTPException(status_code=404, detail="Session not found")


@router.delete("/chat/history/{session_id}")
async def delete_chat_history(session_id: UUID):
    """Delete chat history for a session.
    
    Args:
        session_id: Session UUID
        
    Returns:
        Success message
    """
    from gateway.main import memory
    
    try:
        await memory.delete_session(session_id)
        return {"message": "Session deleted successfully"}
    except SessionNotFoundError:
        raise HTTPException(status_code=404, detail="Session not found")
