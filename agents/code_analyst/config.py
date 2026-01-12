"""Configuration for the Code Analyst agent."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class CodeAnalystConfig(BaseSettings):
    """Configuration settings for the Code Analyst agent."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    # Server configuration
    port: int = 8004
    host: str = "0.0.0.0"
    
    # Anthropic API configuration
    anthropic_api_key: str = ""
    
    # Neo4j configuration
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "fastapimcp123"
    
    # Logging
    log_level: str = "INFO"
