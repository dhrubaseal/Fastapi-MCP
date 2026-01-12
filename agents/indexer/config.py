"""Configuration for the Indexer agent."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class IndexerConfig(BaseSettings):
    """Configuration settings for the Indexer agent."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    # Server configuration
    port: int = 8002
    host: str = "0.0.0.0"
    
    # Neo4j configuration
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "fastapimcp123"
    
    # Redis configuration
    redis_url: str = "redis://localhost:6379"
    
    # Repository configuration
    repo_cache_dir: str = "/tmp/repos"
    
    # Indexing configuration
    batch_size: int = 10
    max_workers: int = 4
    
    # Logging
    log_level: str = "INFO"
