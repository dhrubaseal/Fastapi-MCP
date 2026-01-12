"""Custom exceptions for the multi-agent system."""

from typing import Optional
from uuid import UUID


class AgentError(Exception):
    """Base exception for all agent errors."""
    
    def __init__(self, message: str, agent_type: Optional[str] = None) -> None:
        """Initialize agent error.
        
        Args:
            message: Error message
            agent_type: Optional agent type that raised the error
        """
        super().__init__(message)
        self.message = message
        self.agent_type = agent_type


class OrchestrationError(AgentError):
    """Error in orchestrator operations."""
    
    def __init__(self, message: str) -> None:
        """Initialize orchestration error.
        
        Args:
            message: Error message
        """
        super().__init__(message, agent_type="orchestrator")


class SynthesisError(AgentError):
    """Error in response synthesis."""
    
    def __init__(self, message: str) -> None:
        """Initialize synthesis error.
        
        Args:
            message: Error message
        """
        super().__init__(message, agent_type="orchestrator")


class GraphQueryError(AgentError):
    """Error in graph query operations."""
    
    def __init__(self, query: str, message: str) -> None:
        """Initialize graph query error.
        
        Args:
            query: The query that caused the error
            message: Error message
        """
        super().__init__(f"Graph query error: {message}", agent_type="graph_query")
        self.query = query


class ParsingError(AgentError):
    """Error in code parsing operations."""
    
    def __init__(self, file_path: str, message: str) -> None:
        """Initialize parsing error.
        
        Args:
            file_path: Path to the file that caused the error
            message: Error message
        """
        super().__init__(f"Parsing error in {file_path}: {message}", agent_type="indexer")
        self.file_path = file_path


class RepositoryCloneError(AgentError):
    """Error in repository cloning operations."""
    
    def __init__(self, message: str) -> None:
        """Initialize repository clone error.
        
        Args:
            message: Error message
        """
        super().__init__(message, agent_type="indexer")


class ContextError(AgentError):
    """Error in context/memory operations."""
    
    def __init__(self, message: str) -> None:
        """Initialize context error.
        
        Args:
            message: Error message
        """
        super().__init__(message, agent_type="memory")


class SessionNotFoundError(ContextError):
    """Error when session is not found."""
    
    def __init__(self, session_id: UUID) -> None:
        """Initialize session not found error.
        
        Args:
            session_id: The session ID that was not found
        """
        super().__init__(f"Session not found: {session_id}")
        self.session_id = session_id
