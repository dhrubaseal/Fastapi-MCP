"""Graph statistics API endpoints."""

import logging

from fastapi import APIRouter, HTTPException

# Import will happen at runtime to avoid circular import

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/graph/statistics")
async def get_graph_statistics():
    """Get knowledge graph statistics.
    
    Returns:
        Graph statistics including entity counts, relationship counts, etc.
    """
    from gateway.main import neo4j
    try:
        stats = await neo4j.get_graph_statistics()
        return stats
    except Exception as e:
        logger.error("Failed to get graph statistics: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
