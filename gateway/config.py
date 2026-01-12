"""Configuration for the FastAPI Gateway."""

import json
from typing import List, Union

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class GatewayConfig(BaseSettings):
    """Configuration settings for the FastAPI Gateway."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_prefix="",
        case_sensitive=False,
    )
    
    # Server configuration
    host: str = "0.0.0.0"
    port: int = 8000
    environment: str = "development"
    
    # Agent URLs
    orchestrator_url: str = "http://localhost:8001"
    indexer_url: str = "http://localhost:8002"
    graph_query_url: str = "http://localhost:8003"
    code_analyst_url: str = "http://localhost:8004"
    search_url: str = "http://localhost:8005"
    
    # Neo4j configuration
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "fastapimcp123"
    
    # Redis configuration
    redis_url: str = "redis://localhost:6379"
    
    # CORS configuration - can be JSON string or comma-separated string
    cors_origins: Union[str, List[str]] = "http://localhost:3000,http://localhost:8000"
    
    # Logging
    log_level: str = "INFO"
    
    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        """Parse CORS origins from string or list.
        
        Args:
            v: String (comma-separated or JSON) or list
            
        Returns:
            List of origins
        """
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            # Try JSON first
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    return parsed
            except (json.JSONDecodeError, TypeError):
                pass
            # Fall back to comma-separated
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return ["http://localhost:3000", "http://localhost:8000"]