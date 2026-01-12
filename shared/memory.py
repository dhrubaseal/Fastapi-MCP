"""Conversation memory management using Redis."""

import json
import logging
from datetime import datetime
from typing import Optional
from uuid import UUID

import redis.asyncio as redis
from redis.asyncio import Redis
from redis.exceptions import RedisError

from shared.exceptions import ContextError, SessionNotFoundError
from shared.models import ConversationContext, Message

logger = logging.getLogger(__name__)


class ConversationMemory:
    """Manages conversation context and history using Redis."""
    
    def __init__(
        self,
        redis_url: str,
        ttl_seconds: int = 3600,  # 1 hour default
    ) -> None:
        """Initialize the conversation memory.
        
        Args:
            redis_url: Redis connection URL
            ttl_seconds: Time-to-live for conversation sessions
        """
        self.redis_url = redis_url
        self.ttl_seconds = ttl_seconds
        self._client: Optional[Redis] = None
    
    async def connect(self) -> None:
        """Connect to Redis."""
        try:
            self._client = redis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
            await self._client.ping()
            logger.info("Successfully connected to Redis")
        except RedisError as e:
            logger.error("Failed to connect to Redis: %s", e)
            raise ContextError(f"Cannot connect to Redis: {e}")
    
    async def close(self) -> None:
        """Close the Redis connection."""
        if self._client:
            await self._client.close()
            logger.info("Closed Redis connection")
    
    def _get_session_key(self, session_id: UUID) -> str:
        """Get Redis key for a session.
        
        Args:
            session_id: Session UUID
            
        Returns:
            Redis key string
        """
        return f"session:{session_id}"
    
    async def create_session(
        self,
        session_id: Optional[UUID] = None,
    ) -> ConversationContext:
        """Create a new conversation session.
        
        Args:
            session_id: Optional session ID (generated if not provided)
            
        Returns:
            New conversation context
        """
        if not self._client:
            raise ContextError("Not connected to Redis")
        
        context = ConversationContext(session_id=session_id) if session_id else ConversationContext()
        
        key = self._get_session_key(context.session_id)
        value = context.model_dump_json()
        
        await self._client.setex(key, self.ttl_seconds, value)
        logger.info("Created session %s", context.session_id)
        
        return context
    
    async def get_session(self, session_id: UUID) -> ConversationContext:
        """Retrieve a conversation session.
        
        Args:
            session_id: Session UUID
            
        Returns:
            Conversation context
            
        Raises:
            SessionNotFoundError: If session doesn't exist
        """
        if not self._client:
            raise ContextError("Not connected to Redis")
        
        key = self._get_session_key(session_id)
        value = await self._client.get(key)
        
        if not value:
            raise SessionNotFoundError(session_id)
        
        context = ConversationContext.model_validate_json(value)
        
        # Refresh TTL on access
        await self._client.expire(key, self.ttl_seconds)
        
        return context
    
    async def update_session(self, context: ConversationContext) -> None:
        """Update a conversation session.
        
        Args:
            context: Updated conversation context
        """
        if not self._client:
            raise ContextError("Not connected to Redis")
        
        context.updated_at = datetime.utcnow()
        
        key = self._get_session_key(context.session_id)
        value = context.model_dump_json()
        
        await self._client.setex(key, self.ttl_seconds, value)
        logger.debug("Updated session %s", context.session_id)
    
    async def add_message(
        self,
        session_id: UUID,
        message: Message,
    ) -> ConversationContext:
        """Add a message to a conversation session.
        
        Args:
            session_id: Session UUID
            message: Message to add
            
        Returns:
            Updated conversation context
        """
        context = await self.get_session(session_id)
        context.messages.append(message)
        await self.update_session(context)
        
        return context
    
    async def delete_session(self, session_id: UUID) -> None:
        """Delete a conversation session.
        
        Args:
            session_id: Session UUID
        """
        if not self._client:
            raise ContextError("Not connected to Redis")
        
        key = self._get_session_key(session_id)
        await self._client.delete(key)
        logger.info("Deleted session %s", session_id)
    
    async def cache_agent_response(
        self,
        cache_key: str,
        response: str,
        ttl_seconds: Optional[int] = None,
    ) -> None:
        """Cache an agent response.
        
        Args:
            cache_key: Unique cache key
            response: Response to cache
            ttl_seconds: Optional custom TTL
        """
        if not self._client:
            raise ContextError("Not connected to Redis")
        
        key = f"cache:agent:{cache_key}"
        ttl = ttl_seconds or self.ttl_seconds
        
        await self._client.setex(key, ttl, response)
        logger.debug("Cached agent response with key %s", cache_key)
    
    async def get_cached_response(self, cache_key: str) -> Optional[str]:
        """Retrieve a cached agent response.
        
        Args:
            cache_key: Cache key
            
        Returns:
            Cached response or None if not found
        """
        if not self._client:
            raise ContextError("Not connected to Redis")
        
        key = f"cache:agent:{cache_key}"
        value = await self._client.get(key)
        
        return value if value else None
    
    async def store_routing_decision(
        self,
        query: str,
        agents: list[str],
    ) -> None:
        """Store a query routing decision for analytics.
        
        Args:
            query: User query
            agents: List of agent types used
        """
        if not self._client:
            raise ContextError("Not connected to Redis")
        
        key = "routing:decisions"
        value = json.dumps({
            "query": query,
            "agents": agents,
            "timestamp": datetime.utcnow().isoformat(),
        })
        
        await self._client.lpush(key, value)
        # Keep only last 1000 decisions
        await self._client.ltrim(key, 0, 999)
        logger.debug("Stored routing decision")
    
    async def get_routing_analytics(self) -> list[dict]:
        """Get recent routing decisions for analytics.
        
        Returns:
            List of recent routing decisions
        """
        if not self._client:
            raise ContextError("Not connected to Redis")
        
        key = "routing:decisions"
        values = await self._client.lrange(key, 0, 99)  # Last 100
        
        return [json.loads(v) for v in values]
