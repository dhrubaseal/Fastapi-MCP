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
        # Transform field names for API compatibility
        # Map total_entities to total_nodes for backward compatibility
        if "total_entities" in stats:
            stats["total_nodes"] = stats["total_entities"]
        # Transform entities_by_type to nodes_by_type
        if "entities_by_type" in stats:
            stats["nodes_by_type"] = {
                item.get("type", "unknown"): item.get("count", 0)
                for item in stats["entities_by_type"]
            }
        return stats
    except Exception as e:
        logger.error("Failed to get graph statistics: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
