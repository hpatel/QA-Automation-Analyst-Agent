"""Workflows module - Temporal workflow definitions."""

from qa_agent.workflows.investigation import (
    IssueInvestigationWorkflow,
    ServiceInvestigationWorkflow,
)

__all__ = [
    "IssueInvestigationWorkflow",
    "ServiceInvestigationWorkflow",
]
