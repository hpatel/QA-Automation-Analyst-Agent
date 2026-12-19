"""Shared Pydantic schemas for the QA Agent Platform."""

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class IssueCategory(StrEnum):
    """Issue classification categories."""
    APPLICATION_DEFECT = "application_defect"
    API_SERVICE_DEFECT = "api_service_defect"
    PERFORMANCE_ISSUE = "performance_issue"
    INTEGRATION_ISSUE = "integration_issue"
    DATA_INTEGRITY_ISSUE = "data_integrity_issue"
    CONFIGURATION_ISSUE = "configuration_issue"
    ENVIRONMENT_ISSUE = "environment_issue"
    OPERATIONAL_INCIDENT = "operational_incident"
    FEATURE_REQUEST = "feature_request"
    GENERAL_DISCUSSION = "general_discussion"


class IssueSeverity(StrEnum):
    """Issue severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class IssuePriority(StrEnum):
    """Issue priority levels."""
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class IssueStatus(StrEnum):
    """Issue lifecycle states."""
    DETECTED = "DETECTED"
    QUEUED = "QUEUED"
    INVESTIGATING = "INVESTIGATING"
    ENVIRONMENT_READY = "ENVIRONMENT_READY"
    REPRODUCING = "REPRODUCING"
    TESTING = "TESTING"
    GENERATING_TESTS = "GENERATING_TESTS"
    COMPLETED = "COMPLETED"
    DUPLICATE = "DUPLICATE"
    NOT_REPRODUCIBLE = "NOT_REPRODUCIBLE"
    NEEDS_HUMAN_REVIEW = "NEEDS_HUMAN_REVIEW"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"


class TestType(StrEnum):
    """Test execution types."""
    API = "api"
    INTEGRATION = "integration"
    UI = "ui"
    DATABASE = "database"
    EVENT = "event"


class TestStatus(StrEnum):
    """Test execution status."""
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class DependencyCriticality(StrEnum):
    """Dependency criticality levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class DependencyType(StrEnum):
    """Dependency relationship types."""
    APPLICATION_TO_API = "application_to_api"
    APPLICATION_TO_SERVICE = "application_to_service"
    SERVICE_TO_DATABASE = "service_to_database"
    SERVICE_TO_CACHE = "service_to_cache"
    SERVICE_TO_MESSAGING = "service_to_messaging"
    SERVICE_TO_EXTERNAL_API = "service_to_external_api"
    SERVICE_TO_SERVICE = "service_to_service"


# Base schemas
class TimestampMixin(BaseModel):
    """Mixin for timestamp fields."""
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class IDMixin(BaseModel):
    """Mixin for ID field."""
    id: UUID = Field(default_factory=uuid4)


# Issue schemas
class IssueBase(BaseModel):
    """Base issue schema."""
    source: str = Field(..., description="Source system (e.g., slack)")
    source_ref: str = Field(..., description="Reference in source system")
    title: str = Field(..., max_length=500)
    description: str | None = None
    correlation_id: UUID = Field(default_factory=uuid4)
    category: IssueCategory
    severity: IssueSeverity
    priority: IssuePriority
    environment: str | None = None
    error_message: str | None = None
    endpoints: list[str] = Field(default_factory=list)
    reproduction_info: str | None = None
    application_ids: list[UUID] = Field(default_factory=list)
    service_ids: list[UUID] = Field(default_factory=list)


class IssueCreate(IssueBase):
    """Schema for creating an issue."""
    pass


class IssueUpdate(BaseModel):
    """Schema for updating an issue."""
    title: str | None = None
    description: str | None = None
    category: IssueCategory | None = None
    severity: IssueSeverity | None = None
    priority: IssuePriority | None = None
    status: IssueStatus | None = None
    environment: str | None = None
    error_message: str | None = None
    endpoints: list[str] | None = None
    reproduction_info: str | None = None
    application_ids: list[UUID] | None = None
    service_ids: list[UUID] | None = None
    workflow_id: str | None = None


class IssueResponse(IssueBase, IDMixin, TimestampMixin):
    """Schema for issue response."""
    issue_id: UUID = Field(alias="id")
    status: IssueStatus = IssueStatus.DETECTED
    workflow_id: str | None = None
    correlation_id: UUID
    parent_issue_id: UUID | None = None
    completed_at: datetime | None = None

    model_config = ConfigDict(populate_by_name=True)


class IssueLifecycleEntry(BaseModel):
    """Issue lifecycle history entry."""
    id: int
    issue_id: UUID
    from_state: IssueStatus | None
    to_state: IssueStatus
    actor: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


# Application schemas
class ApplicationBase(BaseModel):
    """Base application schema."""
    name: str = Field(..., max_length=200)
    description: str | None = None
    business_owner: str | None = None
    technical_owner: str | None = None
    slack_channels: list[str] = Field(default_factory=list)
    github_repos: list[str] = Field(default_factory=list)
    confluence_spaces: list[str] = Field(default_factory=list)
    tech_stack: list[str] = Field(default_factory=list)
    environments: list[str] = Field(default_factory=list)
    test_suites: list[str] = Field(default_factory=list)


class ApplicationCreate(ApplicationBase):
    """Schema for creating an application."""
    pass


class ApplicationUpdate(BaseModel):
    """Schema for updating an application."""
    name: str | None = None
    description: str | None = None
    business_owner: str | None = None
    technical_owner: str | None = None
    slack_channels: list[str] | None = None
    github_repos: list[str] | None = None
    confluence_spaces: list[str] | None = None
    tech_stack: list[str] | None = None
    environments: list[str] | None = None
    test_suites: list[str] | None = None


class ApplicationResponse(ApplicationBase, IDMixin, TimestampMixin):
    """Schema for application response."""
    application_id: UUID = Field(alias="id")

    model_config = ConfigDict(populate_by_name=True)


# Service schemas
class ServiceBase(BaseModel):
    """Base service schema."""
    name: str = Field(..., max_length=200)
    application_id: UUID
    api_endpoints: list[str] = Field(default_factory=list)
    repository: str | None = None
    runtime: str | None = None
    database_dependencies: list[str] = Field(default_factory=list)
    cache_dependencies: list[str] = Field(default_factory=list)
    messaging_dependencies: list[str] = Field(default_factory=list)
    external_integrations: list[str] = Field(default_factory=list)
    ownership: str | None = None


class ServiceCreate(ServiceBase):
    """Schema for creating a service."""
    pass


class ServiceUpdate(BaseModel):
    """Schema for updating a service."""
    name: str | None = None
    application_id: UUID | None = None
    api_endpoints: list[str] | None = None
    repository: str | None = None
    runtime: str | None = None
    database_dependencies: list[str] | None = None
    cache_dependencies: list[str] | None = None
    messaging_dependencies: list[str] | None = None
    external_integrations: list[str] | None = None
    ownership: str | None = None


class ServiceResponse(ServiceBase, IDMixin, TimestampMixin):
    """Schema for service response."""
    service_id: UUID = Field(alias="id")

    model_config = ConfigDict(populate_by_name=True)


# Dependency schemas
class DependencyBase(BaseModel):
    """Base dependency schema."""
    source_type: str = Field(..., pattern="^(application|service)$")
    source_id: UUID
    target_type: str = Field(..., pattern="^(service|database|cache|messaging|external_api)$")
    target_id: UUID
    relationship: str | None = None
    criticality: DependencyCriticality = DependencyCriticality.MEDIUM
    version: str | None = None
    environments: list[str] = Field(default_factory=list)


class DependencyCreate(DependencyBase):
    """Schema for creating a dependency."""
    pass


class DependencyResponse(DependencyBase, IDMixin, TimestampMixin):
    """Schema for dependency response."""
    dependency_id: UUID = Field(alias="id")
    verified_at: datetime | None = None

    model_config = ConfigDict(populate_by_name=True)


# Environment schemas
class EnvironmentBase(BaseModel):
    """Base environment schema."""
    name: str = Field(..., max_length=100)
    display_name: str | None = None
    type: str = Field(..., pattern="^(qa|integration|staging|production)$")
    application_versions: dict[str, str] = Field(default_factory=dict)
    service_versions: dict[str, str] = Field(default_factory=dict)
    config_references: dict[str, Any] = Field(default_factory=dict)
    database_dependencies: dict[str, Any] = Field(default_factory=dict)
    messaging_dependencies: dict[str, Any] = Field(default_factory=dict)
    credentials_refs: dict[str, Any] = Field(default_factory=dict)
    test_fixtures: dict[str, Any] = Field(default_factory=dict)
    health_checks: dict[str, Any] = Field(default_factory=dict)
    automation_capabilities: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class EnvironmentCreate(EnvironmentBase):
    """Schema for creating an environment."""
    pass


class EnvironmentResponse(EnvironmentBase, IDMixin, TimestampMixin):
    """Schema for environment response."""
    environment_id: UUID = Field(alias="id")

    model_config = ConfigDict(populate_by_name=True)


# Test Execution schemas
class TestExecutionBase(BaseModel):
    """Base test execution schema."""
    issue_id: UUID
    workflow_id: str | None = None
    test_type: TestType
    target_service_id: UUID | None = None
    environment: str
    test_selection_criteria: dict[str, Any] = Field(default_factory=dict)


class TestExecutionCreate(TestExecutionBase):
    """Schema for creating a test execution."""
    pass


class TestExecutionResponse(TestExecutionBase, IDMixin, TimestampMixin):
    """Schema for test execution response."""
    execution_id: UUID = Field(alias="id")
    status: TestStatus = TestStatus.PENDING
    results: dict[str, Any] = Field(default_factory=dict)
    evidence: dict[str, Any] = Field(default_factory=dict)
    started_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = ConfigDict(populate_by_name=True)


# Agent State schemas (used by LangGraph agents)
class ServiceInfo(BaseModel):
    """Service information for agent state."""
    service_id: UUID
    name: str
    application_id: UUID
    endpoints: list[str] = Field(default_factory=list)
    impact_reason: str = "direct"


class IssueData(BaseModel):
    """Issue data for agent state."""
    issue_id: UUID
    source: str
    source_ref: str
    title: str
    description: str | None = None
    category: IssueCategory
    severity: IssueSeverity
    priority: IssuePriority
    environment: str | None = None
    error_message: str | None = None
    endpoints: list[str] = Field(default_factory=list)
    reproduction_info: str | None = None
    application_ids: list[UUID] = Field(default_factory=list)
    service_ids: list[UUID] = Field(default_factory=list)


class InvestigationFindings(BaseModel):
    """Investigation findings from external systems."""
    slack_analysis: dict = Field(default_factory=dict)
    jira_tickets: list[dict] = Field(default_factory=list)
    confluence_docs: list[dict] = Field(default_factory=list)
    github_changes: list[dict] = Field(default_factory=list)
    gcp_logs: dict = Field(default_factory=dict)
    deployment_history: list[dict] = Field(default_factory=list)
    root_cause_hypothesis: str | None = None


class ReproductionResult(BaseModel):
    """Reproduction result."""
    reproduced: bool
    reproduction_steps: list[str] = Field(default_factory=list)
    evidence: dict = Field(default_factory=dict)
    error_details: str | None = None
    test_type: TestType = TestType.API


class TestInfo(BaseModel):
    """Test information."""
    test_id: UUID
    name: str
    file_path: str
    test_type: TestType
    endpoint: str | None = None
    service_id: UUID | None = None


class ValidationResult(BaseModel):
    """Test validation result."""
    test_id: UUID
    passed: bool
    detects_defect: bool
    flaky: bool
    execution_time_ms: int
    error_message: str | None = None


class EnvironmentProfile(BaseModel):
    """Environment profile for testing."""
    environment_id: UUID
    name: str
    type: str
    application_versions: dict = Field(default_factory=dict)
    service_versions: dict = Field(default_factory=dict)
    health_checks: dict = Field(default_factory=dict)
    automation_capabilities: dict = Field(default_factory=dict)


# Reproduction Planning schemas
class ReproductionStep(BaseModel):
    """A single step in a reproduction plan."""
    step_id: UUID = Field(default_factory=uuid4)
    type: TestType
    description: str
    endpoint: str = ""
    method: str = ""
    payload: dict = Field(default_factory=dict)
    expected_status: int | None = None
    expected_response: dict = Field(default_factory=dict)
    ui_actions: list[dict] = Field(default_factory=list)
    assertions: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    cleanup: list[str] = Field(default_factory=list)
    requires_approval: bool = False
    approval_reason: str | None = None


class ReproductionPlan(BaseModel):
    """Complete reproduction plan for an issue."""
    plan_id: UUID = Field(default_factory=uuid4)
    issue_id: UUID
    steps: list[ReproductionStep] = Field(default_factory=list)
    estimated_duration_minutes: int = 0
    prerequisites: list[str] = Field(default_factory=list)
    cleanup: list[str] = Field(default_factory=list)


# Reproduction Result Classification
class ReproductionClassification(StrEnum):
    """Classification of reproduction result."""
    REPRODUCIBLE = "reproducible"
    NOT_REPRODUCIBLE = "not_reproducible"
    INTERMITTENT = "intermittent"
    UNABLE_TO_VALIDATE = "unable_to_validate"
    BLOCKED = "blocked"


class ReproductionClassificationResult(BaseModel):
    """Result of reproduction classification."""
    classification: ReproductionClassification
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_summary: str
    recommended_action: str
    requires_human_review: bool = False
    review_reason: str | None = None


# Generated Test schemas
class GeneratedTestBase(BaseModel):
    """Base generated test schema."""
    issue_id: UUID
    execution_id: UUID | None = None
    service_id: UUID
    test_type: TestType
    file_path: str
    test_code: str
    detects_defect: bool = False


class GeneratedTestCreate(GeneratedTestBase):
    """Schema for creating a generated test."""
    pass


class GeneratedTestResponse(GeneratedTestBase, IDMixin, TimestampMixin):
    """Schema for generated test response."""
    test_id: UUID = Field(alias="id")
    validation_status: str = "PENDING"
    pr_url: str | None = None
    pr_status: str | None = None
    validated_at: datetime | None = None

    model_config = ConfigDict(populate_by_name=True)


# Workflow schemas
class WorkflowInput(BaseModel):
    """Input for issue investigation workflow."""
    issue_id: UUID
    correlation_id: UUID
    priority: IssuePriority = IssuePriority.P1
    timeout_hours: int = 24


class WorkflowOutput(BaseModel):
    """Output from issue investigation workflow."""
    issue_id: UUID
    status: IssueStatus
    findings: dict[str, Any] = Field(default_factory=dict)
    test_results: dict[str, Any] = Field(default_factory=dict)
    generated_tests: list[GeneratedTestResponse] = Field(default_factory=list)
    report_url: str | None = None


class ServiceInvestigationInput(BaseModel):
    """Input for service investigation child workflow."""
    parent_issue_id: UUID
    correlation_id: UUID
    service_id: UUID
    investigation_scope: str = "full"
    parent_findings: dict[str, Any] = Field(default_factory=dict)


class ServiceInvestigationOutput(BaseModel):
    """Output from service investigation child workflow."""
    service_id: UUID
    findings: dict[str, Any] = Field(default_factory=dict)
    reproduction_result: dict[str, Any] = Field(default_factory=dict)
    test_results: dict[str, Any] = Field(default_factory=dict)
    generated_tests: list[GeneratedTestResponse] = Field(default_factory=list)


# Pagination schemas
class PaginatedResponse(BaseModel):
    """Generic paginated response."""
    items: list[Any]
    total: int
    limit: int
    offset: int


# Health check schema
class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    environment: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
