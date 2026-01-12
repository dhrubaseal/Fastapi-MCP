"""WebSocket API endpoints for streaming chat."""

import json
import logging
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException

import httpx

from shared.models import Message, MessageRole
from shared.exceptions import SessionNotFoundError
from gateway.config import GatewayConfig

router = APIRouter()
logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages WebSocket connections."""
    
    def __init__(self):
        """Initialize connection manager."""
        self.active_connections: list[WebSocket] = []
    
    async def connect(self, websocket: WebSocket) -> None:
        """Accept a WebSocket connection.
        
        Args:
            websocket: WebSocket connection
        """
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info("WebSocket connection established")
    
    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a WebSocket connection.
        
        Args:
            websocket: WebSocket connection
        """
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info("WebSocket connection closed")
    
    async def send_personal_message(self, message: str, websocket: WebSocket) -> None:
        """Send a message to a specific WebSocket connection.
        
        Args:
            message: Message to send
            websocket: WebSocket connection
        """
        try:
            await websocket.send_text(message)
        except Exception as e:
            logger.error("Failed to send WebSocket message: %s", e)


manager = ConnectionManager()
config = GatewayConfig()


async def websocket_chat_endpoint(websocket: WebSocket):
    """WebSocket endpoint for streaming chat.
    
    Args:
        websocket: WebSocket connection
    """
    await manager.connect(websocket)
    session_id: UUID | None = None
    
    try:
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            query = message_data.get("message", "")
            session_id_str = message_data.get("session_id")
            
            from gateway.main import memory
            
            # Get or create session
            if session_id_str:
                try:
                    session_id = UUID(session_id_str)
                    context = await memory.get_session(session_id)
                except SessionNotFoundError:
                    context = await memory.create_session(session_id=session_id)
                    session_id = context.session_id
            else:
                context = await memory.create_session()
                session_id = context.session_id
            
            # Add user message
            user_message = Message(role=MessageRole.USER, content=query)
            await memory.add_message(session_id, user_message)
            
            # Send session ID back to client
            await manager.send_personal_message(
                json.dumps({
                    "type": "session_id",
                    "session_id": str(session_id),
                }),
                websocket,
            )
            
            # Call orchestrator agent
            orchestrator_url = config.orchestrator_url
            
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.post(
                        f"{orchestrator_url}/mcp/call_tool",
                        json={
                            "tool": "orchestrate_query",
                            "arguments": {
                                "query": query,
                                "session_id": str(session_id),
                            },
                        },
                    )
                    
                    if response.status_code == 200:
                        result = response.json()
                        response_text = result.get("response", "I couldn't generate a response.")
                        
                        # Stream response in chunks
                        chunk_size = 50
                        for i in range(0, len(response_text), chunk_size):
                            chunk = response_text[i:i + chunk_size]
                            await manager.send_personal_message(
                                json.dumps({
                                    "type": "chunk",
                                    "content": chunk,
                                }),
                                websocket,
                            )
                        
                        # Send completion message
                        await manager.send_personal_message(
                            json.dumps({
                                "type": "complete",
                                "message": response_text,
                            }),
                            websocket,
                        )
                        
                        # Add assistant message to context
                        assistant_message = Message(
                            role=MessageRole.ASSISTANT,
                            content=response_text,
                        )
                        await memory.add_message(session_id, assistant_message)
                    else:
                        error_msg = "Failed to process query"
                        await manager.send_personal_message(
                            json.dumps({
                                "type": "error",
                                "message": error_msg,
                            }),
                            websocket,
                        )
            
            except Exception as e:
                logger.error("Query processing failed: %s", e, exc_info=True)
                await manager.send_personal_message(
                    json.dumps({
                        "type": "error",
                        "message": f"Error: {str(e)}",
                    }),
                    websocket,
                )
    
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.error("WebSocket error: %s", e, exc_info=True)
        manager.disconnect(websocket)
        try:
            await websocket.close()
        except Exception:
            pass


# Add WebSocket route
@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    """WebSocket endpoint for streaming chat."""
    await websocket_chat_endpoint(websocket)
