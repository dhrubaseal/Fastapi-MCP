"""Structured logging configuration with correlation IDs."""

import logging
import sys
from contextvars import ContextVar
from typing import Optional
from uuid import UUID

# Context variable for correlation ID
correlation_id_var: ContextVar[Optional[UUID]] = ContextVar("correlation_id", default=None)


class CorrelationIdFilter(logging.Filter):
    """Add correlation ID to log records."""
    
    def filter(self, record: logging.LogRecord) -> bool:
        """Add correlation_id attribute to the record.
        
        Args:
            record: Log record to filter
            
        Returns:
            Always True to pass all records
        """
        correlation_id = correlation_id_var.get()
        record.correlation_id = str(correlation_id) if correlation_id else "N/A"
        return True


def setup_logging(
    level: str = "INFO",
    service_name: str = "fastapi-mcp",
) -> None:
    """Configure structured logging for the application.
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        service_name: Name of the service for log identification
    """
    # Create formatter with correlation ID
    formatter = logging.Formatter(
        fmt=(
            "%(asctime)s | %(levelname)-8s | %(name)s | "
            "correlation_id=%(correlation_id)s | "
            "%(message)s"
        ),
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Add console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(CorrelationIdFilter())
    root_logger.addHandler(console_handler)
    
    # Set specific loggers to appropriate levels
    logging.getLogger("neo4j").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("redis").setLevel(logging.WARNING)
    
    logging.info("Logging configured for service: %s at level: %s", service_name, level)


def set_correlation_id(correlation_id: UUID) -> None:
    """Set correlation ID for the current context.
    
    Args:
        correlation_id: Request correlation ID
    """
    correlation_id_var.set(correlation_id)


def get_correlation_id() -> Optional[UUID]:
    """Get correlation ID for the current context.
    
    Returns:
        Current correlation ID or None
    """
    return correlation_id_var.get()


def clear_correlation_id() -> None:
    """Clear correlation ID from the current context."""
    correlation_id_var.set(None)
