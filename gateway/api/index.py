"""Indexing API endpoints."""

import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import httpx

router = APIRouter()
logger = logging.getLogger(__name__)


class IndexRequest(BaseModel):
    """Request to index a repository."""
    repository_url: str
    incremental: bool = False


@router.post("/index")
async def trigger_indexing(request: IndexRequest):
    """Trigger repository indexing.
    
    Args:
        request: Index request with repository URL
        
    Returns:
        Job information
    """
    from gateway.config import GatewayConfig
    config = GatewayConfig()
    
    try:
        indexer_url = config.indexer_url
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{indexer_url}/mcp/call_tool",
                json={
                    "tool": "index_repository",
                    "arguments": {
                        "repository_url": request.repository_url,
                        "incremental": request.incremental,
                    },
                },
            )
            
            if response.status_code != 200:
                logger.error("Indexer call failed: %s", response.text)
                raise HTTPException(
                    status_code=500,
                    detail="Failed to start indexing",
                )
            
            response_data = response.json()
            # Extract result from {"result": {...}} wrapper
            result = response_data.get("result", response_data)
        
        logger.info("Started indexing job for %s", request.repository_url)
        return result
    
    except Exception as e:
        logger.error("Indexing request failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/index/status/{job_id}")
async def get_indexing_status(job_id: UUID):
    """Get indexing job status.
    
    Args:
        job_id: Job UUID
        
    Returns:
        Job status information
    """
    from gateway.config import GatewayConfig
    config = GatewayConfig()
    
    try:
        indexer_url = config.indexer_url
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{indexer_url}/mcp/call_tool",
                json={
                    "tool": "get_index_status",
                    "arguments": {"job_id": str(job_id)},
                },
            )
            
            if response.status_code != 200:
                raise HTTPException(
                    status_code=404,
                    detail="Job not found",
                )
            
            response_data = response.json()
            # Extract result from {"result": {...}} wrapper
            result = response_data.get("result", response_data)
            return result
    
    except Exception as e:
        logger.error("Status check failed: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
