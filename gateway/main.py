"""FastAPI Gateway - Main entry point for the multi-agent system."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from shared.logging_config import setup_logging
from shared.memory import ConversationMemory
from shared.neo4j_client import Neo4jClient
from gateway.api import chat, health, index, websocket
from gateway.api.graph import router as graph_router
from gateway.config import GatewayConfig

logger = logging.getLogger(__name__)

# Global configuration
config = GatewayConfig()

# Global clients
memory: ConversationMemory
neo4j: Neo4jClient


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """Application lifespan manager."""
    global memory, neo4j
    
    # Startup
    logger.info("Starting FastAPI Gateway...")
    
    # Initialize clients
    memory = ConversationMemory(redis_url=config.redis_url)
    await memory.connect()
    
    neo4j = Neo4jClient(
        uri=config.neo4j_uri,
        user=config.neo4j_user,
        password=config.neo4j_password,
    )
    await neo4j.connect()
    
    # Create Neo4j constraints
    await neo4j.create_constraints()
    
    logger.info("Gateway startup complete")
    
    yield
    
    # Shutdown
    logger.info("Shutting down FastAPI Gateway...")
    await memory.close()
    await neo4j.close()
    logger.info("Gateway shutdown complete")


# Create FastAPI application
app = FastAPI(
    title="FastAPI MCP Multi-Agent System",
    description="Production-ready multi-agent system for FastAPI codebase analysis",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(chat.router, prefix="/api", tags=["chat"])
app.include_router(index.router, prefix="/api", tags=["indexing"])
app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(graph_router, prefix="/api", tags=["graph"])
app.include_router(websocket.router, prefix="", tags=["websocket"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "FastAPI MCP Multi-Agent System",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health")
async def health_check():
    """Quick health check."""
    return {"status": "healthy"}


def main() -> None:
    """Main entry point."""
    setup_logging(level=config.log_level, service_name="gateway")
    
    import uvicorn
    uvicorn.run(
        "gateway.main:app",
        host=config.host,
        port=config.port,
        log_level=config.log_level.lower(),
        reload=config.environment == "development",
    )


if __name__ == "__main__":
    main()
