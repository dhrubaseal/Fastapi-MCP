"""Pydantic models for the multi-agent system."""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class AgentType(str, Enum):
    """Types of agents in the system."""
    
    ORCHESTRATOR = "orchestrator"
    INDEXER = "indexer"
    GRAPH_QUERY = "graph_query"
    CODE_ANALYST = "code_analyst"
    SEARCH = "search"


class MessageRole(str, Enum):
    """Message roles in conversation."""
    
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class QueryIntent(str, Enum):
    """Types of query intents."""
    
    SIMPLE_LOOKUP = "simple_lookup"
    RELATIONSHIP_QUERY = "relationship_query"
    CODE_ANALYSIS = "code_analysis"
    PATTERN_DETECTION = "pattern_detection"
    COMPLEX_SYNTHESIS = "complex_synthesis"
    INDEXING = "indexing"


class EntityType(str, Enum):
    """Types of code entities."""
    
    MODULE = "Module"
    CLASS = "Class"
    FUNCTION = "Function"
    METHOD = "Method"
    PARAMETER = "Parameter"
    DECORATOR = "Decorator"
    IMPORT = "Import"
    DOCSTRING = "Docstring"
    FILE = "File"


class RelationshipType(str, Enum):
    """Types of relationships between entities."""
    
    CONTAINS = "CONTAINS"
    IMPORTS = "IMPORTS"
    INHERITS_FROM = "INHERITS_FROM"
    CALLS = "CALLS"
    DECORATED_BY = "DECORATED_BY"
    HAS_PARAMETER = "HAS_PARAMETER"
    DOCUMENTED_BY = "DOCUMENTED_BY"
    DEPENDS_ON = "DEPENDS_ON"


class JobStatus(str, Enum):
    """Indexing job status."""
    
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Message(BaseModel):
    """A message in a conversation."""
    
    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True


class ConversationContext(BaseModel):
    """Conversation context and history."""
    
    session_id: UUID = Field(default_factory=uuid4)
    messages: List[Message] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_query_intent: Optional[QueryIntent] = None
    active_entities: List[str] = Field(default_factory=list)
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True


class ChatRequest(BaseModel):
    """Chat request model."""
    
    message: str
    session_id: Optional[UUID] = None
    stream: bool = False


class ChatResponse(BaseModel):
    """Chat response model."""
    
    message: str
    session_id: UUID
    agents_used: List[AgentType] = Field(default_factory=list)
    execution_time_ms: float
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True


class QueryAnalysis(BaseModel):
    """Query analysis result."""
    
    intent: QueryIntent
    entities: List[str] = Field(default_factory=list)
    required_agents: List[AgentType] = Field(default_factory=list)
    complexity_score: float = Field(ge=0.0, le=1.0)
    needs_synthesis: bool = False
    suggested_tools: Dict[AgentType, List[str]] = Field(default_factory=dict)
    reasoning: Optional[str] = None
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True


class AgentRequest(BaseModel):
    """Request to an agent."""
    
    agent_type: AgentType
    tool: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[UUID] = None
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True


class AgentResponse(BaseModel):
    """Response from an agent."""
    
    agent_type: AgentType
    tool: str
    result: Any
    execution_time_ms: float
    error: Optional[str] = None
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True


class CodeEntity(BaseModel):
    """A code entity extracted from source code."""
    
    id: str
    type: EntityType
    name: str
    qualified_name: str
    file_path: str
    line_start: int
    line_end: int
    docstring: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True


class IndexingJob(BaseModel):
    """Indexing job information."""
    
    job_id: UUID = Field(default_factory=uuid4)
    repository_url: str
    status: JobStatus = JobStatus.PENDING
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    total_files: int = 0
    processed_files: int = 0
    total_entities: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True
