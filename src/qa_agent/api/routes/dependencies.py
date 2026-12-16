"""API routes for dependency management."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from qa_agent.registry.repository import DependencyRepository
from qa_agent.shared.database import get_session
from qa_agent.shared.schemas import (
    DependencyCreate,
    DependencyResponse,
    PaginatedResponse,
)

router = APIRouter(prefix="/dependencies", tags=["dependencies"])


class DependencyListParams(BaseModel):
    """Query parameters for listing dependencies."""
    source_type: str | None = None
    source_id: UUID | None = None
    target_type: str | None = None
    target_id: UUID | None = None
    limit: int = Query(20, ge=1, le=100)
    offset: int = Query(0, ge=0)


async def get_dep_repo() -> DependencyRepository:
    """Dependency to get dependency repository."""
    async with get_session() as session:
        yield DependencyRepository(session)


@router.post(
    "",
    response_model=DependencyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new dependency",
)
async def create_dependency(
    dep_data: DependencyCreate,
    repo: DependencyRepository = Depends(get_dep_repo),
) -> DependencyResponse:
    """Create a new dependency relationship."""
    dep = await repo.create(dep_data)
    return DependencyResponse.model_validate(dep)


@router.get(
    "/{dependency_id}",
    response_model=DependencyResponse,
    summary="Get dependency by ID",
)
async def get_dependency(
    dependency_id: UUID,
    repo: DependencyRepository = Depends(get_dep_repo),
) -> DependencyResponse:
    """Get dependency details by ID."""
    dep = await repo.get(dependency_id)
    if not dep:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dependency {dependency_id} not found",
        )
    return DependencyResponse.model_validate(dep)


@router.get(
    "",
    response_model=PaginatedResponse,
    summary="List dependencies",
)
async def list_dependencies(
    params: DependencyListParams = Depends(),
    repo: DependencyRepository = Depends(get_dep_repo),
) -> PaginatedResponse:
    """List dependencies with filters."""
    deps = []
    if params.source_type and params.source_id:
        deps = await repo.list_by_source(params.source_type, params.source_id)
    elif params.target_type and params.target_id:
        deps = await repo.list_by_target(params.target_type, params.target_id)

    return PaginatedResponse(
        items=[DependencyResponse.model_validate(d) for d in deps],
        total=len(deps),
        limit=params.limit,
        offset=params.offset,
    )


@router.get(
    "/graph/{source_type}/{source_id}",
    response_model=dict,
    summary="Get dependency graph",
)
async def get_dependency_graph(
    source_type: str,
    source_id: UUID,
    direction: str = Query("downstream", pattern="^(downstream|upstream|both)$"),
    repo: DependencyRepository = Depends(get_dep_repo),
) -> dict:
    """Get dependency graph from a source node."""
    deps = await repo.get_dependency_graph(source_type, source_id, direction)

    nodes = set()
    edges = []

    for dep in deps:
        nodes.add(f"{dep.source_type}:{dep.source_id}")
        nodes.add(f"{dep.target_type}:{dep.target_id}")
        edges.append({
            "source": f"{dep.source_type}:{dep.source_id}",
            "target": f"{dep.target_type}:{dep.target_id}",
            "relationship": dep.relationship,
            "criticality": dep.criticality,
        })

    return {
        "nodes": [{"id": n, "type": n.split(":")[0]} for n in nodes],
        "edges": edges,
    }


@router.delete(
    "/{dependency_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete dependency",
)
async def delete_dependency(
    dependency_id: UUID,
    repo: DependencyRepository = Depends(get_dep_repo),
) -> None:
    """Delete a dependency."""
    deleted = await repo.delete(dependency_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dependency {dependency_id} not found",
        )
