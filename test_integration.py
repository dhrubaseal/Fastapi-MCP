"""Integration tests for the multi-agent system."""

import asyncio
import pytest
from uuid import UUID

from shared.models import (
    ChatRequest,
    EntityType,
    IndexingJob,
    MessageRole,
)
from shared.neo4j_client import Neo4jClient
from shared.memory import ConversationMemory


@pytest.fixture
async def neo4j_client():
    """Neo4j client fixture."""
    client = Neo4jClient(
        uri="bolt://localhost:7687",
        user="neo4j",
        password="fastapimcp123",
    )
    await client.connect()
    yield client
    await client.close()


@pytest.fixture
async def memory_client():
    """Memory client fixture."""
    client = ConversationMemory(redis_url="redis://localhost:6379")
    await client.connect()
    yield client
    await client.close()


class TestNeo4jClient:
    """Test Neo4j client operations."""
    
    @pytest.mark.asyncio
    async def test_connection(self, neo4j_client):
        """Test database connection."""
        # Connection is established in fixture
        assert neo4j_client._driver is not None
    
    @pytest.mark.asyncio
    async def test_create_constraints(self, neo4j_client):
        """Test constraint creation."""
        await neo4j_client.create_constraints()
        # Should not raise any errors
    
    @pytest.mark.asyncio
    async def test_find_entity(self, neo4j_client):
        """Test finding entities."""
        entities = await neo4j_client.find_entity_by_name("FastAPI", EntityType.CLASS)
        # May or may not find entities depending on indexing
        assert isinstance(entities, list)
    
    @pytest.mark.asyncio
    async def test_get_statistics(self, neo4j_client):
        """Test getting graph statistics."""
        stats = await neo4j_client.get_statistics()
        assert "total_nodes" in stats
        assert "total_relationships" in stats
        assert isinstance(stats["total_nodes"], int)


class TestConversationMemory:
    """Test conversation memory operations."""
    
    @pytest.mark.asyncio
    async def test_create_session(self, memory_client):
        """Test session creation."""
        context = await memory_client.create_session()
        assert context.session_id is not None
        assert len(context.messages) == 0
    
    @pytest.mark.asyncio
    async def test_add_message(self, memory_client):
        """Test adding messages to session."""
        context = await memory_client.create_session()
        
        from shared.models import Message
        message = Message(role=MessageRole.USER, content="Test message")
        
        updated_context = await memory_client.add_message(context.session_id, message)
        assert len(updated_context.messages) == 1
        assert updated_context.messages[0].content == "Test message"
    
    @pytest.mark.asyncio
    async def test_get_session(self, memory_client):
        """Test retrieving session."""
        # Create session
        context = await memory_client.create_session()
        session_id = context.session_id
        
        # Retrieve session
        retrieved = await memory_client.get_session(session_id)
        assert retrieved.session_id == session_id
    
    @pytest.mark.asyncio
    async def test_cache_response(self, memory_client):
        """Test caching agent responses."""
        await memory_client.cache_agent_response("test_key", "test_response")
        
        cached = await memory_client.get_cached_response("test_key")
        assert cached == "test_response"


class TestAPIEndpoints:
    """Test FastAPI endpoints (requires running server)."""
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_health_check(self):
        """Test health check endpoint."""
        import httpx
        
        async with httpx.AsyncClient() as client:
            response = await client.get("http://localhost:8000/health")
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "healthy"
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_chat_endpoint(self):
        """Test chat endpoint."""
        import httpx
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8000/api/chat",
                json={
                    "message": "What is FastAPI?",
                    "stream": False,
                },
                timeout=30.0,
            )
            
            assert response.status_code == 200
            data = response.json()
            assert "message" in data
            assert "session_id" in data
            assert "agents_used" in data
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_indexing_endpoint(self):
        """Test indexing endpoint."""
        import httpx
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8000/api/index",
                json={
                    "repository_url": "https://github.com/tiangolo/fastapi.git",
                    "incremental": False,
                },
                timeout=60.0,
            )
            
            assert response.status_code == 200
            data = response.json()
            assert "job_id" in data
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_agents_health(self):
        """Test agents health check."""
        import httpx
        
        async with httpx.AsyncClient() as client:
            response = await client.get("http://localhost:8000/api/agents/health")
            assert response.status_code == 200
            data = response.json()
            assert "agents" in data


class TestEndToEnd:
    """End-to-end workflow tests."""
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_complete_workflow(self):
        """Test complete query workflow."""
        import httpx
        
        async with httpx.AsyncClient() as client:
            # 1. Check health
            health_response = await client.get("http://localhost:8000/health")
            assert health_response.status_code == 200
            
            # 2. Send query
            chat_response = await client.post(
                "http://localhost:8000/api/chat",
                json={"message": "What is the FastAPI class?"},
                timeout=30.0,
            )
            assert chat_response.status_code == 200
            
            chat_data = chat_response.json()
            session_id = chat_data["session_id"]
            
            # 3. Send follow-up query
            followup_response = await client.post(
                "http://localhost:8000/api/chat",
                json={
                    "message": "What methods does it have?",
                    "session_id": session_id,
                },
                timeout=30.0,
            )
            assert followup_response.status_code == 200
            
            # 4. Get chat history
            history_response = await client.get(
                f"http://localhost:8000/api/chat/history/{session_id}"
            )
            assert history_response.status_code == 200
            
            history_data = history_response.json()
            assert len(history_data["messages"]) >= 4  # 2 user + 2 assistant


class TestQueryAnalysis:
    """Test query analysis and routing."""
    
    @pytest.mark.asyncio
    async def test_simple_query_classification(self):
        """Test simple query intent classification."""
        from agents.orchestrator.tools import _fallback_analysis
        
        query = "What is the FastAPI class?"
        analysis = _fallback_analysis(query)
        
        assert analysis.intent is not None
        assert len(analysis.required_agents) > 0
    
    @pytest.mark.asyncio
    async def test_complex_query_classification(self):
        """Test complex query classification."""
        from agents.orchestrator.tools import _fallback_analysis
        
        query = "How does dependency injection work and what patterns does it use?"
        analysis = _fallback_analysis(query)
        
        assert analysis.complexity_score > 0.5
        assert analysis.needs_synthesis


# Pytest configuration
def pytest_configure(config):
    """Configure pytest."""
    config.addinivalue_line(
        "markers", "integration: mark test as integration test (requires running servers)"
    )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])