"""API routes for issue management."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from qa_agent.shared.database import get_session
from qa_agent.shared.repository import IssueRepository
from qa_agent.shared.schemas import (
    IssueCategory,
    IssueCreate,
    IssueResponse,
    IssueSeverity,
    IssueStatus,
    IssueUpdate,
    PaginatedResponse,
)

router = APIRouter(prefix="/issues", tags=["issues"])


class IssueListParams(BaseModel):
    """Query parameters for listing issues."""
    status: IssueStatus | None = None
    application_id: UUID | None = None
    service_id: UUID | None = None
    severity: IssueSeverity | None = None
    category: IssueCategory | None = None
    limit: int = Query(20, ge=1, le=100)
    offset: int = Query(0, ge=0)


async def get_issue_repo() -> IssueRepository:
    """Dependency to get issue repository."""
    async with get_session() as session:
        yield IssueRepository(session)


@router.post(
    "",
    response_model=IssueResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new issue",
)
async def create_issue(
    issue_data: IssueCreate,
    repo: IssueRepository = Depends(get_issue_repo),
) -> IssueResponse:
    """Create a new issue from normalized intake data."""
    # Check for duplicate
    existing = await repo.get_by_source_ref(issue_data.source, issue_data.source_ref)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Issue already exists for {issue_data.source}:{issue_data.source_ref}",
        )

    issue = await repo.create(issue_data)
    return IssueResponse.model_validate(issue)


@router.get(
    "/{issue_id}",
    response_model=IssueResponse,
    summary="Get issue by ID",
)
async def get_issue(
    issue_id: UUID,
    repo: IssueRepository = Depends(get_issue_repo),
) -> IssueResponse:
    """Get issue details by ID."""
    issue = await repo.get(issue_id)
    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue {issue_id} not found",
        )
    return IssueResponse.model_validate(issue)


@router.get(
    "",
    response_model=PaginatedResponse,
    summary="List issues with filters",
)
async def list_issues(
    params: IssueListParams = Depends(),
    repo: IssueRepository = Depends(get_issue_repo),
) -> PaginatedResponse:
    """List issues with optional filters."""
    issues = await repo.list(
        status=params.status.value if params.status else None,
        application_id=params.application_id,
        service_id=params.service_id,
        severity=params.severity.value if params.severity else None,
        limit=params.limit,
        offset=params.offset,
    )

    total = await repo.count(
        status=params.status.value if params.status else None,
        application_id=params.application_id,
        service_id=params.service_id,
        severity=params.severity.value if params.severity else None,
    )

    return PaginatedResponse(
        items=[IssueResponse.model_validate(i) for i in issues],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )


@router.patch(
    "/{issue_id}",
    response_model=IssueResponse,
    summary="Update issue",
)
async def update_issue(
    issue_id: UUID,
    issue_data: IssueUpdate,
    repo: IssueRepository = Depends(get_issue_repo),
) -> IssueResponse:
    """Update issue fields."""
    issue = await repo.update(issue_id, issue_data)
    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue {issue_id} not found",
        )
    return IssueResponse.model_validate(issue)


@router.post(
    "/{issue_id}/lifecycle",
    response_model=IssueResponse,
    summary="Add lifecycle event",
)
async def add_lifecycle_event(
    issue_id: UUID,
    from_state: IssueStatus | None,
    to_state: IssueStatus,
    actor: str,
    metadata: dict | None = None,
    repo: IssueRepository = Depends(get_issue_repo),
) -> IssueResponse:
    """Add a lifecycle event to an issue."""
    issue = await repo.get(issue_id)
    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Issue {issue_id} not found",
        )

    await repo.add_lifecycle_event(
        issue_id=issue_id,
        from_state=from_state.value if from_state else None,
        to_state=to_state.value,
        actor=actor,
        metadata=metadata or {},
    )

    # Refresh and return
    updated = await repo.get(issue_id)
    return IssueResponse.model_validate(updated)
