"""API routes for environment management."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from qa_agent.registry.repository import EnvironmentRepository
from qa_agent.shared.database import get_session
from qa_agent.shared.schemas import (
    EnvironmentCreate,
    EnvironmentResponse,
    PaginatedResponse,
)

router = APIRouter(prefix="/environments", tags=["environments"])


class EnvironmentListParams(BaseModel):
    """Query parameters for listing environments."""
    type: str | None = None
    is_active: bool | None = None
    limit: int = Query(20, ge=1, le=100)
    offset: int = Query(0, ge=0)


async def get_env_repo() -> EnvironmentRepository:
    """Dependency to get environment repository."""
    async with get_session() as session:
        yield EnvironmentRepository(session)


@router.post(
    "",
    response_model=EnvironmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new environment",
)
async def create_environment(
    env_data: EnvironmentCreate,
    repo: EnvironmentRepository = Depends(get_env_repo),
) -> EnvironmentResponse:
    """Create a new environment in the registry."""
    # Check for duplicate name
    existing = await repo.get_by_name(env_data.name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Environment with name '{env_data.name}' already exists",
        )

    env = await repo.create(env_data)
    return EnvironmentResponse.model_validate(env)


@router.get(
    "/{environment_id}",
    response_model=EnvironmentResponse,
    summary="Get environment by ID",
)
async def get_environment(
    environment_id: UUID,
    repo: EnvironmentRepository = Depends(get_env_repo),
) -> EnvironmentResponse:
    """Get environment details by ID."""
    env = await repo.get(environment_id)
    if not env:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Environment {environment_id} not found",
        )
    return EnvironmentResponse.model_validate(env)


@router.get(
    "",
    response_model=PaginatedResponse,
    summary="List environments",
)
async def list_environments(
    params: EnvironmentListParams = Depends(),
    repo: EnvironmentRepository = Depends(get_env_repo),
) -> PaginatedResponse:
    """List environments with optional filters."""
    envs = await repo.list_all(limit=params.limit, offset=params.offset)

    # Apply filters
    if params.type:
        envs = [e for e in envs if e.type == params.type]
    if params.is_active is not None:
        envs = [e for e in envs if e.is_active == params.is_active]

    return PaginatedResponse(
        items=[EnvironmentResponse.model_validate(e) for e in envs],
        total=len(envs),
        limit=params.limit,
        offset=params.offset,
    )


@router.patch(
    "/{environment_id}",
    response_model=EnvironmentResponse,
    summary="Update environment",
)
async def update_environment(
    environment_id: UUID,
    env_data: dict,
    repo: EnvironmentRepository = Depends(get_env_repo),
) -> EnvironmentResponse:
    """Update environment fields."""
    env = await repo.update(environment_id, env_data)
    if not env:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Environment {environment_id} not found",
        )
    return EnvironmentResponse.model_validate(env)


@router.delete(
    "/{environment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete environment",
)
async def delete_environment(
    environment_id: UUID,
    repo: EnvironmentRepository = Depends(get_env_repo),
) -> None:
    """Delete an environment."""
    deleted = await repo.delete(environment_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Environment {environment_id} not found",
        )
