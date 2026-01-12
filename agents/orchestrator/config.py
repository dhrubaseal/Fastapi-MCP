"""Configuration for the Orchestrator agent."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class OrchestratorConfig(BaseSettings):
    """Configuration settings for the Orchestrator agent."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    # Server configuration
    port: int = 8001
    host: str = "0.0.0.0"
    
    # Anthropic API configuration
    anthropic_api_key: str = ""
    
    # Redis configuration
    redis_url: str = "redis://localhost:6379"
    conversation_ttl: int = 3600  # 1 hour
    
    # Agent URLs for orchestration
    indexer_url: str = "http://localhost:8002"
    graph_query_url: str = "http://localhost:8003"
    code_analyst_url: str = "http://localhost:8004"
    search_url: str = "http://localhost:8005"
    
    # Timeouts
    agent_timeout: float = 30.0
    
    # Logging
    log_level: str = "INFO"
