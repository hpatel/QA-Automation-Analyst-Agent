"""Integration tests for database layer."""

from uuid import uuid4

import pytest
import pytest_asyncio

from qa_agent.registry.repository import (
    ApplicationRepository,
    DependencyRepository,
    EnvironmentRepository,
    ServiceRepository,
)
from qa_agent.shared.database import close_db, get_session, init_db
from qa_agent.shared.repository import (
    FlakyTestStatRepository,
    GeneratedTestRepository,
    IssueRepository,
    TestExecutionRepository,
)
from qa_agent.shared.schemas import (
    ApplicationCreate,
    DependencyCreate,
    EnvironmentCreate,
    GeneratedTestCreate,
    IssueCategory,
    IssueCreate,
    IssuePriority,
    IssueSeverity,
    IssueStatus,
    ServiceCreate,
    TestExecutionCreate,
    TestType,
)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_database():
    """Set up database for integration tests."""
    await init_db()
    yield
    await close_db()


@pytest_asyncio.fixture
async def db_session():
    """Get a database session for testing."""
    async with get_session() as session:
        yield session


class TestApplicationRepository:
    """Tests for ApplicationRepository."""

    async def test_create_and_get_application(self, db_session):
        """Test creating and retrieving an application."""
        repo = ApplicationRepository(db_session)

        app_data = ApplicationCreate(
            name="Test Application",
            description="A test application",
            business_owner="product-team",
            technical_owner="backend-team",
            slack_channels=["C123"],
            github_repos=["org/test-app"],
            tech_stack=["Python", "FastAPI"],
            environments=["dev", "staging"],
            test_suites=["unit", "integration"],
        )

        app = await repo.create(app_data)
        assert app.application_id is not None
        assert app.name == "Test Application"

        # Retrieve
        retrieved = await repo.get(app.application_id)
        assert retrieved is not None
        assert retrieved.name == "Test Application"
        assert retrieved.business_owner == "product-team"

    async def test_list_applications(self, db_session):
        """Test listing applications."""
        repo = ApplicationRepository(db_session)

        # Create multiple
        for i in range(3):
            await repo.create(ApplicationCreate(
                name=f"App {i}",
                description=f"Description {i}",
            ))

        apps = await repo.list(limit=10)
        assert len(apps) >= 3

    async def test_update_application(self, db_session):
        """Test updating an application."""
        repo = ApplicationRepository(db_session)

        app = await repo.create(ApplicationCreate(name="Original"))
        updated = await repo.update(app.application_id, {"name": "Updated", "description": "New desc"})

        assert updated is not None
        assert updated.name == "Updated"
        assert updated.description == "New desc"

    async def test_delete_application(self, db_session):
        """Test deleting an application."""
        repo = ApplicationRepository(db_session)

        app = await repo.create(ApplicationCreate(name="To Delete"))
        deleted = await repo.delete(app.application_id)
        assert deleted is True

        retrieved = await repo.get(app.application_id)
        assert retrieved is None


class TestServiceRepository:
    """Tests for ServiceRepository."""

    async def test_create_and_get_service(self, db_session):
        """Test creating and retrieving a service."""
        app_repo = ApplicationRepository(db_session)
        app = await app_repo.create(ApplicationCreate(name="Parent App"))

        repo = ServiceRepository(db_session)

        service_data = ServiceCreate(
            name="Test Service",
            application_id=app.application_id,
            api_endpoints=["/api/test"],
            repository="org/test-service",
            runtime="Python 3.11",
            database_dependencies=["test_db"],
        )

        service = await repo.create(service_data)
        assert service.service_id is not None
        assert service.name == "Test Service"
        assert service.application_id == app.application_id

        retrieved = await repo.get(service.service_id)
        assert retrieved is not None
        assert retrieved.api_endpoints == ["/api/test"]

    async def test_list_by_application(self, db_session):
        """Test listing services by application."""
        app_repo = ApplicationRepository(db_session)
        app = await app_repo.create(ApplicationCreate(name="App for Services"))

        repo = ServiceRepository(db_session)

        for i in range(3):
            await repo.create(ServiceCreate(
                name=f"Service {i}",
                application_id=app.application_id,
            ))

        services = await repo.list_by_application(app.application_id)
        assert len(services) == 3


class TestDependencyRepository:
    """Tests for DependencyRepository."""

    async def test_create_dependency(self, db_session):
        """Test creating a dependency."""
        app_repo = ApplicationRepository(db_session)
        app = await app_repo.create(ApplicationCreate(name="Dep App"))

        svc_repo = ServiceRepository(db_session)
        svc = await svc_repo.create(ServiceCreate(name="Dep Service", application_id=app.application_id))

        repo = DependencyRepository(db_session)

        dep_data = DependencyCreate(
            source_type="service",
            source_id=svc.service_id,
            target_type="database",
            target_id=uuid4(),
            relationship="reads/writes",
            criticality="high",
        )

        dep = await repo.create(dep_data)
        assert dep.dependency_id is not None
        assert dep.source_type == "service"
        assert dep.criticality == "high"

    async def test_list_by_source(self, db_session):
        """Test listing dependencies by source."""
        app_repo = ApplicationRepository(db_session)
        app = await app_repo.create(ApplicationCreate(name="Dep Source App"))

        svc_repo = ServiceRepository(db_session)
        svc = await svc_repo.create(ServiceCreate(name="Source Service", application_id=app.application_id))

        repo = DependencyRepository(db_session)

        target_id = uuid4()
        await repo.create(DependencyCreate(
            source_type="service",
            source_id=svc.service_id,
            target_type="database",
            target_id=target_id,
        ))
        await repo.create(DependencyCreate(
            source_type="service",
            source_id=svc.service_id,
            target_type="cache",
            target_id=uuid4(),
        ))

        deps = await repo.list_by_source("service", svc.service_id)
        assert len(deps) == 2


class TestEnvironmentRepository:
    """Tests for EnvironmentRepository."""

    async def test_create_environment(self, db_session):
        """Test creating an environment."""
        repo = EnvironmentRepository(db_session)

        env_data = EnvironmentCreate(
            name="test-env",
            display_name="Test Environment",
            type="qa",
            application_versions={"app-1": "v1.0"},
            health_checks={"api": "/health"},
        )

        env = await repo.create(env_data)
        assert env.environment_id is not None
        assert env.name == "test-env"
        assert env.type == "qa"

    async def test_get_by_name(self, db_session):
        """Test getting environment by name."""
        repo = EnvironmentRepository(db_session)

        await repo.create(EnvironmentCreate(name="named-env", type="staging"))
        env = await repo.get_by_name("named-env")

        assert env is not None
        assert env.name == "named-env"


class TestIssueRepository:
    """Tests for IssueRepository."""

    async def test_create_issue(self, db_session):
        """Test creating an issue."""
        repo = IssueRepository(db_session)

        issue_data = IssueCreate(
            source="slack",
            source_ref="C123/1234567890.123456",
            title="Test Issue",
            description="Test description",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
            environment="staging",
        )

        issue = await repo.create(issue_data)
        assert issue.issue_id is not None
        assert issue.title == "Test Issue"
        assert issue.status == IssueStatus.DETECTED

    async def test_get_by_source_ref(self, db_session):
        """Test getting issue by source reference."""
        repo = IssueRepository(db_session)

        issue_data = IssueCreate(
            source="slack",
            source_ref="C123/unique-ref",
            title="Unique Issue",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.MEDIUM,
            priority=IssuePriority.P2,
        )

        await repo.create(issue_data)
        issue = await repo.get_by_source_ref("slack", "C123/unique-ref")

        assert issue is not None
        assert issue.source_ref == "C123/unique-ref"

    async def test_list_with_filters(self, db_session):
        """Test listing issues with filters."""
        repo = IssueRepository(db_session)

        app_id = uuid4()
        for i in range(3):
            await repo.create(IssueCreate(
                source="slack",
                source_ref=f"C123/ref-{i}",
                title=f"Issue {i}",
                category=IssueCategory.APPLICATION_DEFECT,
                severity=IssueSeverity.HIGH if i < 2 else IssueSeverity.LOW,
                priority=IssuePriority.P1 if i < 2 else IssuePriority.P3,
                application_ids=[app_id] if i < 2 else [],
            ))

        # Filter by severity
        high_issues = await repo.list(severity="high")
        assert len(high_issues) >= 2

        # Filter by application
        app_issues = await repo.list(application_id=app_id)
        assert len(app_issues) >= 2

    async def test_lifecycle_events(self, db_session):
        """Test adding lifecycle events."""
        repo = IssueRepository(db_session)

        issue = await repo.create(IssueCreate(
            source="slack",
            source_ref="C123/lifecycle",
            title="Lifecycle Test",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.MEDIUM,
            priority=IssuePriority.P2,
        ))

        event = await repo.add_lifecycle_event(
            issue_id=issue.issue_id,
            from_state=IssueStatus.DETECTED,
            to_state=IssueStatus.QUEUED,
            actor="test_actor",
            metadata={"key": "value"},
        )

        assert event.id is not None
        assert event.to_state == IssueStatus.QUEUED

        # Verify issue was updated
        retrieved = await repo.get(issue.issue_id)
        assert len(retrieved.lifecycle_events) == 1


class TestTestExecutionRepository:
    """Tests for TestExecutionRepository."""

    async def test_create_execution(self, db_session):
        """Test creating a test execution."""
        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/exec",
            title="Execution Test",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.MEDIUM,
            priority=IssuePriority.P2,
        ))

        repo = TestExecutionRepository(db_session)

        exec_data = TestExecutionCreate(
            issue_id=issue.issue_id,
            workflow_id="workflow-123",
            test_type=TestType.API,
            environment="staging",
        )

        execution = await repo.create(exec_data)
        assert execution.execution_id is not None
        assert execution.test_type == TestType.API
        assert execution.status == "PENDING"


class TestGeneratedTestRepository:
    """Tests for GeneratedTestRepository."""

    async def test_create_generated_test(self, db_session):
        """Test creating a generated test."""
        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/gen",
            title="Generated Test",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.MEDIUM,
            priority=IssuePriority.P2,
        ))

        svc_repo = ServiceRepository(db_session)
        app_repo = ApplicationRepository(db_session)
        app = await app_repo.create(ApplicationCreate(name="Gen App"))
        svc = await svc_repo.create(ServiceCreate(name="Gen Service", application_id=app.application_id))

        repo = GeneratedTestRepository(db_session)

        test_data = GeneratedTestCreate(
            issue_id=issue.issue_id,
            service_id=svc.service_id,
            test_type=TestType.API,
            file_path="tests/test_gen.py",
            test_code="def test_something(): assert True",
            detects_defect=True,
        )

        test = await repo.create(test_data)
        assert test.test_id is not None
        assert test.file_path == "tests/test_gen.py"


class TestFlakyTestStatRepository:
    """Tests for FlakyTestStatRepository."""

    async def test_record_run(self, db_session):
        """Test recording test runs."""
        repo = FlakyTestStatRepository(db_session)

        # Record some runs
        await repo.record_run("tests/test_a.py", "test_func", True)
        await repo.record_run("tests/test_a.py", "test_func", False)
        await repo.record_run("tests/test_a.py", "test_func", True)

        stat = await repo.get_or_create("tests/test_a.py", "test_func")
        assert stat.total_runs == 3
        assert stat.failed_runs == 1
        assert stat.flake_rate == pytest.approx(1/3)
