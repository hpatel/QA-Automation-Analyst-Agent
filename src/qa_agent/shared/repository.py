"""Repository layer for shared domain entities."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from qa_agent.shared.models import (
    FlakyTestStat,
    GeneratedTest,
    Issue,
    IssueLifecycle,
    TestExecution,
)
from qa_agent.shared.schemas import (
    GeneratedTestCreate,
    IssueCreate,
    IssueUpdate,
    TestExecutionCreate,
)


class IssueRepository:
    """Repository for Issue operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: IssueCreate) -> Issue:
        """Create a new issue."""
        issue = Issue(**data.model_dump())
        self.session.add(issue)
        await self.session.flush()
        await self.session.commit()
        await self.session.refresh(issue)
        return issue

    async def get(self, issue_id: UUID) -> Issue | None:
        """Get issue by ID with relationships."""
        result = await self.session.execute(
            select(Issue)
            .options(
                selectinload(Issue.lifecycle_events),
                selectinload(Issue.test_executions),
                selectinload(Issue.generated_tests),
            )
            .where(Issue.issue_id == issue_id)
        )
        return result.scalar_one_or_none()

    async def get_by_source_ref(
        self, source: str, source_ref: str
    ) -> Issue | None:
        """Get issue by source and source reference."""
        result = await self.session.execute(
            select(Issue).where(
                Issue.source == source, Issue.source_ref == source_ref
            )
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        status: str | None = None,
        application_id: UUID | None = None,
        service_id: UUID | None = None,
        severity: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Issue]:
        """List issues with filters."""
        query = select(Issue).order_by(Issue.created_at.desc())

        if status:
            query = query.where(Issue.status == status)
        if application_id:
            query = query.where(Issue.application_ids.contains([application_id]))
        if service_id:
            query = query.where(Issue.service_ids.contains([service_id]))
        if severity:
            query = query.where(Issue.severity == severity)

        query = query.limit(limit).offset(offset)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def count(
        self,
        status: str | None = None,
        application_id: UUID | None = None,
        service_id: UUID | None = None,
        severity: str | None = None,
    ) -> int:
        """Count issues with filters."""
        query = select(func.count(Issue.issue_id))

        if status:
            query = query.where(Issue.status == status)
        if application_id:
            query = query.where(Issue.application_ids.contains([application_id]))
        if service_id:
            query = query.where(Issue.service_ids.contains([service_id]))
        if severity:
            query = query.where(Issue.severity == severity)

        result = await self.session.execute(query)
        return result.scalar_one()

    async def update(
        self, issue_id: UUID, data: IssueUpdate
    ) -> Issue | None:
        """Update issue."""
        issue = await self.get(issue_id)
        if not issue:
            return None
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(issue, field, value)
        await self.session.flush()
        await self.session.refresh(issue)
        return issue

    async def add_lifecycle_event(
        self,
        issue_id: UUID,
        from_state: str | None,
        to_state: str,
        actor: str,
        metadata: dict | None = None,
    ) -> IssueLifecycle:
        """Add a lifecycle event to an issue."""
        event = IssueLifecycle(
            issue_id=issue_id,
            from_state=from_state,
            to_state=to_state,
            actor=actor,
            metadata=metadata or {},
        )
        self.session.add(event)
        await self.session.flush()
        return event


class TestExecutionRepository:
    """Repository for TestExecution operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: TestExecutionCreate) -> TestExecution:
        """Create a new test execution."""
        execution = TestExecution(**data.model_dump())
        self.session.add(execution)
        await self.session.flush()
        await self.session.refresh(execution)
        return execution

    async def get(self, execution_id: UUID) -> TestExecution | None:
        """Get test execution by ID."""
        result = await self.session.execute(
            select(TestExecution)
            .options(selectinload(TestExecution.generated_tests))
            .where(TestExecution.execution_id == execution_id)
        )
        return result.scalar_one_or_none()

    async def list_by_issue(
        self, issue_id: UUID, limit: int = 100, offset: int = 0
    ) -> list[TestExecution]:
        """List test executions for an issue."""
        result = await self.session.execute(
            select(TestExecution)
            .where(TestExecution.issue_id == issue_id)
            .order_by(TestExecution.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def list_by_workflow(
        self, workflow_id: str, limit: int = 100, offset: int = 0
    ) -> list[TestExecution]:
        """List test executions for a workflow."""
        result = await self.session.execute(
            select(TestExecution)
            .where(TestExecution.workflow_id == workflow_id)
            .order_by(TestExecution.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update(
        self, execution_id: UUID, data: dict
    ) -> TestExecution | None:
        """Update test execution."""
        execution = await self.get(execution_id)
        if not execution:
            return None
        for field, value in data.items():
            if hasattr(execution, field):
                setattr(execution, field, value)
        await self.session.flush()
        await self.session.refresh(execution)
        return execution


class GeneratedTestRepository:
    """Repository for GeneratedTest operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: GeneratedTestCreate) -> GeneratedTest:
        """Create a new generated test."""
        test = GeneratedTest(**data.model_dump())
        self.session.add(test)
        await self.session.flush()
        await self.session.refresh(test)
        return test

    async def get(self, test_id: UUID) -> GeneratedTest | None:
        """Get generated test by ID."""
        result = await self.session.execute(
            select(GeneratedTest).where(GeneratedTest.test_id == test_id)
        )
        return result.scalar_one_or_none()

    async def list_by_issue(
        self, issue_id: UUID, limit: int = 100, offset: int = 0
    ) -> list[GeneratedTest]:
        """List generated tests for an issue."""
        result = await self.session.execute(
            select(GeneratedTest)
            .where(GeneratedTest.issue_id == issue_id)
            .order_by(GeneratedTest.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def list_by_execution(
        self, execution_id: UUID
    ) -> list[GeneratedTest]:
        """List generated tests for an execution."""
        result = await self.session.execute(
            select(GeneratedTest).where(
                GeneratedTest.execution_id == execution_id
            )
        )
        return list(result.scalars().all())

    async def update(
        self, test_id: UUID, data: dict
    ) -> GeneratedTest | None:
        """Update generated test."""
        test = await self.get(test_id)
        if not test:
            return None
        for field, value in data.items():
            if hasattr(test, field):
                setattr(test, field, value)
        await self.session.flush()
        await self.session.refresh(test)
        return test


class FlakyTestStatRepository:
    """Repository for FlakyTestStat operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_or_create(
        self, test_file_path: str, test_function: str, service_id: UUID | None = None
    ) -> FlakyTestStat:
        """Get or create flaky test stat."""
        result = await self.session.execute(
            select(FlakyTestStat).where(
                FlakyTestStat.test_file_path == test_file_path,
                FlakyTestStat.test_function == test_function,
                FlakyTestStat.service_id == service_id,
            )
        )
        stat = result.scalar_one_or_none()
        if not stat:
            stat = FlakyTestStat(
                test_file_path=test_file_path,
                test_function=test_function,
                service_id=service_id,
            )
            self.session.add(stat)
            await self.session.flush()
        return stat

    async def record_run(
        self, test_file_path: str, test_function: str, passed: bool, service_id: UUID | None = None
    ) -> FlakyTestStat:
        """Record a test run result."""
        stat = await self.get_or_create(test_file_path, test_function, service_id)
        stat.total_runs += 1
        if not passed:
            stat.failed_runs += 1
            stat.last_failed_at = func.now()
        stat.last_run_at = func.now()
        stat.flake_rate = stat.failed_runs / stat.total_runs if stat.total_runs > 0 else 0.0
        await self.session.flush()
        return stat

    async def list_flaky(
        self, threshold: float = 0.1, limit: int = 100
    ) -> list[FlakyTestStat]:
        """List tests with flake rate above threshold."""
        result = await self.session.execute(
            select(FlakyTestStat)
            .where(FlakyTestStat.flake_rate >= threshold)
            .order_by(FlakyTestStat.flake_rate.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
