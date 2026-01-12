"""Configuration for the Graph Query agent."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class GraphQueryConfig(BaseSettings):
    """Configuration settings for the Graph Query agent."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    # Server configuration
    port: int = 8003
    host: str = "0.0.0.0"
    
    # Neo4j configuration
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "fastapimcp123"
    
    # Logging
    log_level: str = "INFO"
