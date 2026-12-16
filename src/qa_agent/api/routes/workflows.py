"""API routes for workflow management."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from qa_agent.shared.schemas import (
    PaginatedResponse,
    WorkflowInput,
)

router = APIRouter(prefix="/workflows", tags=["workflows"])


class WorkflowListParams(BaseModel):
    """Query parameters for listing workflows."""
    issue_id: UUID | None = None
    status: str | None = None
    limit: int = Query(20, ge=1, le=100)
    offset: int = Query(0, ge=0)


@router.post(
    "/investigation",
    response_model=dict,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start issue investigation workflow",
)
async def start_investigation_workflow(
    input_data: WorkflowInput,
) -> dict:
    """Start a new issue investigation workflow."""
    # In production, this would start a Temporal workflow
    # For now, return a mock response
    return {
        "workflow_id": f"investigation-{input_data.issue_id}",
        "status": "STARTED",
        "message": "Workflow started successfully",
    }


@router.get(
    "/{workflow_id}",
    response_model=dict,
    summary="Get workflow status",
)
async def get_workflow_status(
    workflow_id: str,
) -> dict:
    """Get workflow execution status."""
    # In production, this would query Temporal
    return {
        "workflow_id": workflow_id,
        "status": "RUNNING",
        "current_activity": "investigation",
        "progress": 0.3,
        "started_at": "2024-01-15T10:30:00Z",
    }


@router.post(
    "/{workflow_id}/signal",
    response_model=dict,
    summary="Send signal to workflow",
)
async def signal_workflow(
    workflow_id: str,
    signal_name: str,
    payload: dict,
) -> dict:
    """Send a signal to a running workflow."""
    # In production, this would signal Temporal workflow
    return {
        "workflow_id": workflow_id,
        "signal": signal_name,
        "signaled": True,
    }


@router.get(
    "",
    response_model=PaginatedResponse,
    summary="List workflows",
)
async def list_workflows(
    params: WorkflowListParams = Depends(),
) -> PaginatedResponse:
    """List workflows with filters."""
    # In production, this would query Temporal visibility
    return PaginatedResponse(
        items=[],
        total=0,
        limit=params.limit,
        offset=params.offset,
    )


@router.get(
    "/{workflow_id}/history",
    response_model=dict,
    summary="Get workflow execution history",
)
async def get_workflow_history(
    workflow_id: str,
) -> dict:
    """Get workflow execution history."""
    return {
        "workflow_id": workflow_id,
        "history": [],
    }
