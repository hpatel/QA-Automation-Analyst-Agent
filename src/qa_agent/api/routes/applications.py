"""API routes for application registry."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from qa_agent.registry.repository import ApplicationRepository
from qa_agent.shared.database import get_session
from qa_agent.shared.schemas import (
    ApplicationCreate,
    ApplicationResponse,
    ApplicationUpdate,
    PaginatedResponse,
)

router = APIRouter(prefix="/applications", tags=["applications"])


class ApplicationListParams(BaseModel):
    """Query parameters for listing applications."""
    limit: int = Query(20, ge=1, le=100)
    offset: int = Query(0, ge=0)


async def get_app_repo() -> ApplicationRepository:
    """Dependency to get application repository."""
    async with get_session() as session:
        yield ApplicationRepository(session)


@router.post(
    "",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new application",
)
async def create_application(
    app_data: ApplicationCreate,
    repo: ApplicationRepository = Depends(get_app_repo),
) -> ApplicationResponse:
    """Create a new application in the registry."""
    # Check for duplicate name
    existing = await repo.get_by_name(app_data.name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Application with name '{app_data.name}' already exists",
        )

    app = await repo.create(app_data)
    return ApplicationResponse.model_validate(app)


@router.get(
    "/{application_id}",
    response_model=ApplicationResponse,
    summary="Get application by ID",
)
async def get_application(
    application_id: UUID,
    repo: ApplicationRepository = Depends(get_app_repo),
) -> ApplicationResponse:
    """Get application details by ID."""
    app = await repo.get(application_id)
    if not app:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} not found",
        )
    return ApplicationResponse.model_validate(app)


@router.get(
    "",
    response_model=PaginatedResponse,
    summary="List applications",
)
async def list_applications(
    params: ApplicationListParams = Depends(),
    repo: ApplicationRepository = Depends(get_app_repo),
) -> PaginatedResponse:
    """List all applications with pagination."""
    apps = await repo.list(limit=params.limit, offset=params.offset)
    return PaginatedResponse(
        items=[ApplicationResponse.model_validate(a) for a in apps],
        total=len(apps),  # Would use count query in production
        limit=params.limit,
        offset=params.offset,
    )


@router.patch(
    "/{application_id}",
    response_model=ApplicationResponse,
    summary="Update application",
)
async def update_application(
    application_id: UUID,
    app_data: ApplicationUpdate,
    repo: ApplicationRepository = Depends(get_app_repo),
) -> ApplicationResponse:
    """Update application fields."""
    app = await repo.update(application_id, app_data)
    if not app:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} not found",
        )
    return ApplicationResponse.model_validate(app)


@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete application",
)
async def delete_application(
    application_id: UUID,
    repo: ApplicationRepository = Depends(get_app_repo),
) -> None:
    """Delete an application."""
    deleted = await repo.delete(application_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Application {application_id} not found",
        )
