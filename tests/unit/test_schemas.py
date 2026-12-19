"""Unit tests for shared schemas."""

from datetime import datetime
from uuid import uuid4

from qa_agent.shared.schemas import (
    ApplicationCreate,
    ApplicationResponse,
    DependencyCreate,
    DependencyResponse,
    EnvironmentCreate,
    EnvironmentResponse,
    GeneratedTestCreate,
    GeneratedTestResponse,
    HealthResponse,
    IssueCategory,
    IssueCreate,
    IssuePriority,
    IssueResponse,
    IssueSeverity,
    IssueStatus,
    ServiceCreate,
    ServiceResponse,
    TestExecutionCreate,
    TestExecutionResponse,
    TestStatus,
    TestType,
    WorkflowInput,
    WorkflowOutput,
)


class TestEnums:
    """Tests for enum values."""

    def test_issue_category_values(self):
        assert IssueCategory.APPLICATION_DEFECT == "application_defect"
        assert IssueCategory.API_SERVICE_DEFECT == "api_service_defect"
        assert IssueCategory.PERFORMANCE_ISSUE == "performance_issue"

    def test_issue_severity_values(self):
        assert IssueSeverity.CRITICAL == "critical"
        assert IssueSeverity.HIGH == "high"
        assert IssueSeverity.MEDIUM == "medium"
        assert IssueSeverity.LOW == "low"

    def test_issue_priority_values(self):
        assert IssuePriority.P0 == "P0"
        assert IssuePriority.P1 == "P1"
        assert IssuePriority.P2 == "P2"
        assert IssuePriority.P3 == "P3"

    def test_issue_status_values(self):
        assert IssueStatus.DETECTED == "DETECTED"
        assert IssueStatus.QUEUED == "QUEUED"
        assert IssueStatus.INVESTIGATING == "INVESTIGATING"
        assert IssueStatus.COMPLETED == "COMPLETED"
        assert IssueStatus.DUPLICATE == "DUPLICATE"

    def test_test_type_values(self):
        assert TestType.API == "api"
        assert TestType.INTEGRATION == "integration"
        assert TestType.UI == "ui"
        assert TestType.DATABASE == "database"
        assert TestType.EVENT == "event"

    def test_test_status_values(self):
        assert TestStatus.PENDING == "PENDING"
        assert TestStatus.RUNNING == "RUNNING"
        assert TestStatus.COMPLETED == "COMPLETED"
        assert TestStatus.FAILED == "FAILED"


class TestIssueSchemas:
    """Tests for issue schemas."""

    def test_issue_create_valid(self):
        """Test creating a valid issue."""
        issue = IssueCreate(
            source="slack",
            source_ref="C123/1234567890.123456",
            title="Test issue",
            description="Test description",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
            environment="staging",
            error_message="Error details",
            endpoints=["/api/users"],
            reproduction_info="Steps to reproduce",
            application_ids=[uuid4()],
            service_ids=[uuid4()],
        )
        assert issue.title == "Test issue"
        assert issue.category == IssueCategory.APPLICATION_DEFECT
        assert issue.correlation_id is not None

    def test_issue_create_minimal(self):
        """Test creating issue with minimal fields."""
        issue = IssueCreate(
            source="slack",
            source_ref="C123/1234567890.123456",
            title="Minimal issue",
            category=IssueCategory.GENERAL_DISCUSSION,
            severity=IssueSeverity.LOW,
            priority=IssuePriority.P3,
        )
        assert issue.description is None
        assert issue.environment is None
        assert issue.application_ids == []

    def test_issue_response(self):
        """Test issue response schema."""
        issue_id = uuid4()
        correlation_id = uuid4()
        response = IssueResponse(
            id=issue_id,
            source="slack",
            source_ref="C123/1234567890.123456",
            title="Test issue",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
            correlation_id=correlation_id,
            status=IssueStatus.QUEUED,
            workflow_id="workflow-123",
        )
        assert response.issue_id == issue_id
        assert response.status == IssueStatus.QUEUED
        assert response.workflow_id == "workflow-123"


class TestApplicationSchemas:
    """Tests for application schemas."""

    def test_application_create(self):
        """Test creating an application."""
        app = ApplicationCreate(
            name="User Service",
            description="Manages user accounts",
            business_owner="product-team",
            technical_owner="backend-team",
            slack_channels=["C123", "C456"],
            github_repos=["org/user-service"],
            confluence_spaces=["US"],
            tech_stack=["Python", "FastAPI", "PostgreSQL"],
            environments=["dev", "staging", "prod"],
            test_suites=["unit", "integration", "e2e"],
        )
        assert app.name == "User Service"
        assert app.slack_channels == ["C123", "C456"]

    def test_application_response(self):
        """Test application response."""
        app_id = uuid4()
        response = ApplicationResponse(
            id=app_id,
            name="User Service",
            description="Manages user accounts",
        )
        assert response.application_id == app_id


class TestServiceSchemas:
    """Tests for service schemas."""

    def test_service_create(self):
        """Test creating a service."""
        app_id = uuid4()
        service = ServiceCreate(
            name="User API",
            application_id=app_id,
            api_endpoints=["/api/v1/users", "/api/v1/users/{id}"],
            repository="org/user-service",
            runtime="Python 3.11",
            database_dependencies=["users_db"],
            cache_dependencies=["redis-cache"],
            messaging_dependencies=["user-events"],
            external_integrations=["auth-provider"],
            ownership="backend-team",
        )
        assert service.name == "User API"
        assert service.application_id == app_id
        assert service.api_endpoints == ["/api/v1/users", "/api/v1/users/{id}"]

    def test_service_response(self):
        """Test service response."""
        service_id = uuid4()
        app_id = uuid4()
        response = ServiceResponse(
            id=service_id,
            name="User API",
            application_id=app_id,
        )
        assert response.service_id == service_id


class TestDependencySchemas:
    """Tests for dependency schemas."""

    def test_dependency_create(self):
        """Test creating a dependency."""
        source_id = uuid4()
        target_id = uuid4()
        dep = DependencyCreate(
            source_type="service",
            source_id=source_id,
            target_type="database",
            target_id=target_id,
            relationship="reads/writes user data",
            criticality="critical",
            version="1.0",
            environments=["staging", "prod"],
        )
        assert dep.source_type == "service"
        assert dep.criticality == "critical"

    def test_dependency_response(self):
        """Test dependency response."""
        dep_id = uuid4()
        response = DependencyResponse(
            id=dep_id,
            source_type="service",
            source_id=uuid4(),
            target_type="database",
            target_id=uuid4(),
        )
        assert response.dependency_id == dep_id


class TestEnvironmentSchemas:
    """Tests for environment schemas."""

    def test_environment_create(self):
        """Test creating an environment."""
        env = EnvironmentCreate(
            name="staging",
            display_name="Staging Environment",
            type="staging",
            application_versions={"app-1": "v1.2.3"},
            service_versions={"svc-1": "v2.0.0"},
            config_references={"config-map": "staging-config"},
            health_checks={"api": "/health"},
            automation_capabilities={"playwright": True, "pytest": True},
        )
        assert env.name == "staging"
        assert env.type == "staging"
        assert env.automation_capabilities["playwright"] is True

    def test_environment_response(self):
        """Test environment response."""
        env_id = uuid4()
        response = EnvironmentResponse(
            id=env_id,
            name="staging",
            type="staging",
        )
        assert response.environment_id == env_id


class TestTestExecutionSchemas:
    """Tests for test execution schemas."""

    def test_test_execution_create(self):
        """Test creating a test execution."""
        issue_id = uuid4()
        exec = TestExecutionCreate(
            issue_id=issue_id,
            workflow_id="workflow-123",
            test_type=TestType.API,
            target_service_id=uuid4(),
            environment="staging",
            test_selection_criteria={"affected_endpoints": True},
        )
        assert exec.issue_id == issue_id
        assert exec.test_type == TestType.API

    def test_test_execution_response(self):
        """Test test execution response."""
        exec_id = uuid4()
        issue_id = uuid4()
        response = TestExecutionResponse(
            id=exec_id,
            issue_id=issue_id,
            test_type=TestType.API,
            environment="staging",
            status=TestStatus.COMPLETED,
            results={"total": 10, "passed": 9, "failed": 1},
            evidence={"logs_url": "gs://bucket/logs"},
        )
        assert response.execution_id == exec_id
        assert response.status == TestStatus.COMPLETED


class TestGeneratedTestSchemas:
    """Tests for generated test schemas."""

    def test_generated_test_create(self):
        """Test creating a generated test."""
        issue_id = uuid4()
        service_id = uuid4()
        test = GeneratedTestCreate(
            issue_id=issue_id,
            service_id=service_id,
            test_type=TestType.API,
            file_path="tests/api/test_users.py",
            test_code="def test_get_users():\n    assert True",
            detects_defect=True,
        )
        assert test.file_path == "tests/api/test_users.py"
        assert test.detects_defect is True

    def test_generated_test_response(self):
        """Test generated test response."""
        test_id = uuid4()
        response = GeneratedTestResponse(
            id=test_id,
            issue_id=uuid4(),
            service_id=uuid4(),
            test_type=TestType.API,
            file_path="tests/api/test_users.py",
            test_code="def test_get_users():\n    assert True",
            validation_status="VALIDATED",
            pr_url="https://github.com/org/repo/pull/123",
        )
        assert response.test_id == test_id
        assert response.validation_status == "VALIDATED"


class TestWorkflowSchemas:
    """Tests for workflow schemas."""

    def test_workflow_input(self):
        """Test workflow input."""
        input_data = WorkflowInput(
            issue_id=uuid4(),
            correlation_id=uuid4(),
            priority=IssuePriority.P1,
            timeout_hours=24,
        )
        assert input_data.priority == IssuePriority.P1
        assert input_data.timeout_hours == 24

    def test_workflow_output(self):
        """Test workflow output."""
        output = WorkflowOutput(
            issue_id=uuid4(),
            status=IssueStatus.COMPLETED,
            findings={"root_cause": "Null pointer"},
            test_results={"total": 5, "passed": 5},
            report_url="https://example.com/report",
        )
        assert output.status == IssueStatus.COMPLETED
        assert output.report_url == "https://example.com/report"


class TestHealthResponse:
    """Tests for health response."""

    def test_health_response(self):
        """Test health response schema."""
        response = HealthResponse(
            status="healthy",
            version="0.1.0",
            environment="development",
        )
        assert response.status == "healthy"
        assert response.version == "0.1.0"
        assert response.environment == "development"
        assert isinstance(response.timestamp, datetime)
