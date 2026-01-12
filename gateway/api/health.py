"""Health check API endpoints."""

import logging
from typing import Dict, Any

from fastapi import APIRouter, HTTPException
import httpx

from gateway.config import GatewayConfig

router = APIRouter()
logger = logging.getLogger(__name__)
config = GatewayConfig()


@router.get("/agents/health")
async def agents_health():
    """Check health of all agent services.
    
    Returns:
        Health status for all agents
    """
    agents = {
        "orchestrator": config.orchestrator_url,
        "indexer": config.indexer_url,
        "graph_query": config.graph_query_url,
        "code_analyst": config.code_analyst_url,
    }
    
    health_status: Dict[str, Any] = {}
    
    async with httpx.AsyncClient(timeout=5.0) as client:
        for agent_name, agent_url in agents.items():
            try:
                response = await client.get(f"{agent_url}/health")
                health_status[agent_name] = {
                    "status": "healthy" if response.status_code == 200 else "unhealthy",
                    "url": agent_url,
                }
            except Exception as e:
                logger.warning("Agent %s health check failed: %s", agent_name, e)
                health_status[agent_name] = {
                    "status": "unhealthy",
                    "url": agent_url,
                    "error": str(e),
                }
    
    # Check if all agents are healthy
    all_healthy = all(
        status.get("status") == "healthy" for status in health_status.values()
    )
    
    return {
        "overall_status": "healthy" if all_healthy else "degraded",
        "agents": health_status,
    }
