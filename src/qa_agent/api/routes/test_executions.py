"""API routes for test execution management."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from qa_agent.shared.database import get_session
from qa_agent.shared.repository import GeneratedTestRepository, TestExecutionRepository
from qa_agent.shared.schemas import (
    GeneratedTestResponse,
    PaginatedResponse,
    TestExecutionCreate,
    TestExecutionResponse,
    TestStatus,
    TestType,
)

router = APIRouter(prefix="/test-executions", tags=["test-executions"])


class TestExecutionListParams(BaseModel):
    """Query parameters for listing test executions."""
    issue_id: UUID | None = None
    workflow_id: str | None = None
    test_type: TestType | None = None
    status: TestStatus | None = None
    limit: int = Query(20, ge=1, le=100)
    offset: int = Query(0, ge=0)


async def get_exec_repo() -> TestExecutionRepository:
    """Dependency to get test execution repository."""
    async with get_session() as session:
        yield TestExecutionRepository(session)


async def get_gen_repo() -> GeneratedTestRepository:
    """Dependency to get generated test repository."""
    async with get_session() as session:
        yield GeneratedTestRepository(session)


@router.post(
    "",
    response_model=TestExecutionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new test execution",
)
async def create_test_execution(
    exec_data: TestExecutionCreate,
    repo: TestExecutionRepository = Depends(get_exec_repo),
) -> TestExecutionResponse:
    """Create a new test execution record."""
    execution = await repo.create(exec_data)
    return TestExecutionResponse.model_validate(execution)


@router.get(
    "/{execution_id}",
    response_model=TestExecutionResponse,
    summary="Get test execution by ID",
)
async def get_test_execution(
    execution_id: UUID,
    repo: TestExecutionRepository = Depends(get_exec_repo),
) -> TestExecutionResponse:
    """Get test execution details by ID."""
    execution = await repo.get(execution_id)
    if not execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Test execution {execution_id} not found",
        )
    return TestExecutionResponse.model_validate(execution)


@router.get(
    "",
    response_model=PaginatedResponse,
    summary="List test executions",
)
async def list_test_executions(
    params: TestExecutionListParams = Depends(),
    repo: TestExecutionRepository = Depends(get_exec_repo),
) -> PaginatedResponse:
    """List test executions with filters."""
    executions = []
    if params.issue_id:
        executions = await repo.list_by_issue(params.issue_id, limit=params.limit, offset=params.offset)
    elif params.workflow_id:
        executions = await repo.list_by_workflow(params.workflow_id, limit=params.limit, offset=params.offset)

    return PaginatedResponse(
        items=[TestExecutionResponse.model_validate(e) for e in executions],
        total=len(executions),
        limit=params.limit,
        offset=params.offset,
    )


@router.patch(
    "/{execution_id}",
    response_model=TestExecutionResponse,
    summary="Update test execution",
)
async def update_test_execution(
    execution_id: UUID,
    status: TestStatus,
    results: dict | None = None,
    evidence: dict | None = None,
    repo: TestExecutionRepository = Depends(get_exec_repo),
) -> TestExecutionResponse:
    """Update test execution status and results."""
    update_data = {"status": status.value}
    if results:
        update_data["results"] = results
    if evidence:
        update_data["evidence"] = evidence

    execution = await repo.update(execution_id, update_data)
    if not execution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Test execution {execution_id} not found",
        )
    return TestExecutionResponse.model_validate(execution)


@router.get(
    "/{execution_id}/generated-tests",
    response_model=PaginatedResponse,
    summary="List generated tests for execution",
)
async def list_generated_tests_for_execution(
    execution_id: UUID,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    repo: GeneratedTestRepository = Depends(get_gen_repo),
) -> PaginatedResponse:
    """List generated tests for a test execution."""
    tests = await repo.list_by_execution(execution_id)
    return PaginatedResponse(
        items=[GeneratedTestResponse.model_validate(t) for t in tests],
        total=len(tests),
        limit=limit,
        offset=offset,
    )
