"""API routes for service registry."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from qa_agent.registry.repository import ServiceRepository
from qa_agent.shared.database import get_session
from qa_agent.shared.schemas import (
    PaginatedResponse,
    ServiceCreate,
    ServiceResponse,
    ServiceUpdate,
)

router = APIRouter(prefix="/services", tags=["services"])


class ServiceListParams(BaseModel):
    """Query parameters for listing services."""
    application_id: UUID | None = None
    limit: int = Query(20, ge=1, le=100)
    offset: int = Query(0, ge=0)


async def get_service_repo() -> ServiceRepository:
    """Dependency to get service repository."""
    async with get_session() as session:
        yield ServiceRepository(session)


@router.post(
    "",
    response_model=ServiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new service",
)
async def create_service(
    service_data: ServiceCreate,
    repo: ServiceRepository = Depends(get_service_repo),
) -> ServiceResponse:
    """Create a new service in the registry."""
    # Check for duplicate name within application
    existing = await repo.get_by_name(service_data.application_id, service_data.name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Service '{service_data.name}' already exists in application {service_data.application_id}",
        )

    service = await repo.create(service_data)
    return ServiceResponse.model_validate(service)


@router.get(
    "/{service_id}",
    response_model=ServiceResponse,
    summary="Get service by ID",
)
async def get_service(
    service_id: UUID,
    repo: ServiceRepository = Depends(get_service_repo),
) -> ServiceResponse:
    """Get service details by ID."""
    service = await repo.get(service_id)
    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service {service_id} not found",
        )
    return ServiceResponse.model_validate(service)


@router.get(
    "",
    response_model=PaginatedResponse,
    summary="List services",
)
async def list_services(
    params: ServiceListParams = Depends(),
    repo: ServiceRepository = Depends(get_service_repo),
) -> PaginatedResponse:
    """List services with optional application filter."""
    if params.application_id:
        services = await repo.list_by_application(
            params.application_id, limit=params.limit, offset=params.offset
        )
    else:
        services = await repo.list_all(limit=params.limit, offset=params.offset)

    return PaginatedResponse(
        items=[ServiceResponse.model_validate(s) for s in services],
        total=len(services),
        limit=params.limit,
        offset=params.offset,
    )


@router.patch(
    "/{service_id}",
    response_model=ServiceResponse,
    summary="Update service",
)
async def update_service(
    service_id: UUID,
    service_data: ServiceUpdate,
    repo: ServiceRepository = Depends(get_service_repo),
) -> ServiceResponse:
    """Update service fields."""
    service = await repo.update(service_id, service_data)
    if not service:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service {service_id} not found",
        )
    return ServiceResponse.model_validate(service)


@router.delete(
    "/{service_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete service",
)
async def delete_service(
    service_id: UUID,
    repo: ServiceRepository = Depends(get_service_repo),
) -> None:
    """Delete a service."""
    deleted = await repo.delete(service_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Service {service_id} not found",
        )
