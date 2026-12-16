"""Structured logging configuration."""

import sys

import structlog
from structlog.types import EventDict, Processor


def add_correlation_id(logger: structlog.BoundLogger, method_name: str, event_dict: EventDict) -> EventDict:
    """Add correlation ID from contextvars if available."""
    try:
        from contextvars import ContextVar
        correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)
        correlation_id = correlation_id_var.get()
        if correlation_id:
            event_dict["correlation_id"] = correlation_id
    except (ImportError, LookupError):
        pass
    return event_dict


def add_workflow_id(logger: structlog.BoundLogger, method_name: str, event_dict: EventDict) -> EventDict:
    """Add workflow ID from contextvars if available."""
    try:
        from contextvars import ContextVar
        workflow_id_var: ContextVar[str | None] = ContextVar("workflow_id", default=None)
        workflow_id = workflow_id_var.get()
        if workflow_id:
            event_dict["workflow_id"] = workflow_id
    except (ImportError, LookupError):
        pass
    return event_dict


def add_issue_id(logger: structlog.BoundLogger, method_name: str, event_dict: EventDict) -> EventDict:
    """Add issue ID from contextvars if available."""
    try:
        from contextvars import ContextVar
        issue_id_var: ContextVar[str | None] = ContextVar("issue_id", default=None)
        issue_id = issue_id_var.get()
        if issue_id:
            event_dict["issue_id"] = issue_id
    except (ImportError, LookupError):
        pass
    return event_dict


def setup_logging(log_level: str = "INFO", log_format: str = "json") -> None:
    """Configure structured logging."""

    # Shared processors
    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        add_correlation_id,
        add_workflow_id,
        add_issue_id,
    ]

    if log_format == "json":
        # JSON output for production
        processors = shared_processors + [
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ]
    else:
        # Human-readable for development
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Configure standard library logging
    import logging

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper(), logging.INFO),
    )

    # Reduce noise from third-party libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("google").setLevel(logging.WARNING)
    logging.getLogger("temporalio").setLevel(logging.INFO)


def get_logger(name: str) -> structlog.BoundLogger:
    """Get a structured logger instance."""
    return structlog.get_logger(name)
