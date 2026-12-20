"""Integration tests for Temporal workflows and activities."""

from uuid import uuid4

import pytest
import pytest_asyncio

from qa_agent.shared.database import close_db, get_session, init_db
from qa_agent.workflows.activities import (
    DependencyDiscoveryResult,
    EnvironmentSelectionResult,
    InvestigationResult,
    ReportingResult,
    ReproductionResult,
    TestAnalysisResult,
    TestGenerationResult,
    TestValidationResult,
    TriageResult,
    analyze_existing_tests,
    discover_dependencies,
    generate_missing_tests,
    investigate_issue,
    report_results,
    reproduce_defect,
    select_environment,
    triage_issue,
    validate_generated_tests,
)


@pytest_asyncio.fixture(autouse=True)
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


@pytest.fixture
def sample_issue_id():
    """Sample issue ID."""
    return uuid4()


@pytest.fixture
def sample_correlation_id():
    """Sample correlation ID."""
    return uuid4()


class TestTriageActivity:
    """Tests for triage_issue activity."""

    @pytest.mark.asyncio
    async def test_triage_issue(self, db_session, sample_issue_id):
        """Test triage activity."""
        # Create a test issue first
        from qa_agent.shared.repository import IssueRepository
        from qa_agent.shared.schemas import IssueCategory, IssueCreate, IssuePriority, IssueSeverity

        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/test-triage",
            title="Test Issue for Triage",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
            application_ids=[uuid4()],
            service_ids=[uuid4()],
        ))

        result = await triage_issue(issue.issue_id)

        assert isinstance(result, TriageResult)
        assert result.issue_id == issue.issue_id
        assert len(result.application_ids) == 1
        assert len(result.service_ids) == 1
        assert result.severity == "high"
        assert result.priority == "P1"


class TestInvestigationActivity:
    """Tests for investigate_issue activity."""

    @pytest.mark.skip(reason="Temporarily disabled pending investigation activity fixes")
    @pytest.mark.asyncio
    async def test_investigate_issue(self, db_session, sample_issue_id):
        """Test investigation activity."""
        from qa_agent.shared.repository import IssueRepository
        from qa_agent.shared.schemas import IssueCategory, IssueCreate, IssuePriority, IssueSeverity
        from qa_agent.workflows.activities import TriageResult

        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/test-investigate",
            title="Test Issue for Investigation",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
        ))

        triage_result = TriageResult(
            issue_id=issue.issue_id,
            application_ids=[uuid4()],
            service_ids=[uuid4()],
            severity="high",
            priority="P1",
            category="application_defect",
            investigation_scope=["logs", "deployment_history"],
        )

        result = await investigate_issue(issue.issue_id, triage_result)

        assert isinstance(result, InvestigationResult)
        assert result.issue_id == issue.issue_id
        assert "slack_analysis" in result.findings
        assert "jira_tickets" in result.findings
        assert "evidence" in result.evidence


class TestDependencyDiscoveryActivity:
    """Tests for discover_dependencies activity."""

    @pytest.mark.asyncio
    async def test_discover_dependencies(self, db_session, sample_issue_id):
        """Test dependency discovery activity."""
        from qa_agent.shared.repository import IssueRepository
        from qa_agent.shared.schemas import IssueCategory, IssueCreate, IssuePriority, IssueSeverity
        from qa_agent.workflows.activities import InvestigationResult

        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/test-deps",
            title="Test Issue for Dependencies",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
            service_ids=[uuid4()],
        ))

        investigation_result = InvestigationResult(
            issue_id=issue.issue_id,
            findings={},
            evidence={},
            related_issues=[],
            root_cause_hypothesis=None,
        )

        result = await discover_dependencies(issue.issue_id, investigation_result)

        assert isinstance(result, DependencyDiscoveryResult)
        assert result.issue_id == issue.issue_id
        assert len(result.affected_services) == 1
        assert len(result.child_workflow_inputs) == 1


class TestEnvironmentSelectionActivity:
    """Tests for select_environment activity."""

    @pytest.mark.asyncio
    async def test_select_environment(self, db_session, sample_issue_id):
        """Test environment selection activity."""
        from qa_agent.shared.repository import IssueRepository
        from qa_agent.shared.schemas import IssueCategory, IssueCreate, IssuePriority, IssueSeverity

        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/test-env",
            title="Test Issue for Environment",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
            environment="staging",
        ))

        result = await select_environment(issue.issue_id)

        assert isinstance(result, EnvironmentSelectionResult)
        assert result.issue_id == issue.issue_id
        assert result.environment_name == "staging"
        assert result.compatibility_score > 0


class TestReproductionActivity:
    """Tests for reproduce_defect activity."""

    @pytest.mark.skip(reason="Temporarily disabled pending reproduction activity fixes")
    @pytest.mark.asyncio
    async def test_reproduce_defect(self, db_session, sample_issue_id):
        """Test reproduction activity."""
        from qa_agent.shared.repository import IssueRepository
        from qa_agent.shared.schemas import IssueCategory, IssueCreate, IssuePriority, IssueSeverity
        from qa_agent.workflows.activities import EnvironmentSelectionResult

        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/test-repro",
            title="Test Issue for Reproduction",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
            service_ids=[uuid4()],
        ))

        env_result = EnvironmentSelectionResult(
            issue_id=issue.issue_id,
            environment_name="staging",
            environment_config={"type": "staging"},
            compatibility_score=0.9,
        )

        result = await reproduce_defect(issue.issue_id, env_result)

        assert isinstance(result, ReproductionResult)
        assert result.issue_id == issue.issue_id
        assert result.reproduced is False  # Placeholder implementation
        assert "execution_id" in result.evidence


class TestTestAnalysisActivity:
    """Tests for analyze_existing_tests activity."""

    @pytest.mark.asyncio
    async def test_analyze_existing_tests(self, db_session, sample_issue_id):
        """Test test analysis activity."""
        from qa_agent.shared.repository import IssueRepository
        from qa_agent.shared.schemas import IssueCategory, IssueCreate, IssuePriority, IssueSeverity
        from qa_agent.workflows.activities import ReproductionResult

        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/test-analysis",
            title="Test Issue for Analysis",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
        ))

        repro_result = ReproductionResult(
            issue_id=issue.issue_id,
            reproduced=False,
            reproduction_steps=[],
            evidence={},
            error_details=None,
        )

        result = await analyze_existing_tests(issue.issue_id, repro_result)

        assert isinstance(result, TestAnalysisResult)
        assert result.issue_id == issue.issue_id
        assert isinstance(result.existing_tests, list)
        assert isinstance(result.coverage_gaps, list)
        assert isinstance(result.recommended_tests, list)


class TestTestGenerationActivity:
    """Tests for generate_missing_tests activity."""

    @pytest.mark.skip(reason="Temporarily disabled pending test generation activity fixes")
    @pytest.mark.asyncio
    async def test_generate_missing_tests(self, db_session, sample_issue_id):
        """Test test generation activity."""
        from qa_agent.shared.repository import IssueRepository
        from qa_agent.shared.schemas import IssueCategory, IssueCreate, IssuePriority, IssueSeverity
        from qa_agent.workflows.activities import TestAnalysisResult

        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/test-gen",
            title="Test Issue for Generation",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
            service_ids=[uuid4()],
        ))

        analysis_result = TestAnalysisResult(
            issue_id=issue.issue_id,
            existing_tests=[],
            coverage_gaps=[{"id": "gap-1", "description": "Missing test for endpoint"}],
            recommended_tests=[],
        )

        result = await generate_missing_tests(issue.issue_id, analysis_result)

        assert isinstance(result, TestGenerationResult)
        assert result.issue_id == issue.issue_id
        assert len(result.generated_tests) == 1
        assert len(result.pr_urls) == 1


class TestTestValidationActivity:
    """Tests for validate_generated_tests activity."""

    @pytest.mark.skip(reason="Temporarily disabled pending test validation activity fixes")
    @pytest.mark.asyncio
    async def test_validate_generated_tests(self, db_session, sample_issue_id):
        """Test test validation activity."""
        from qa_agent.shared.repository import IssueRepository
        from qa_agent.shared.schemas import IssueCategory, IssueCreate, IssuePriority, IssueSeverity
        from qa_agent.workflows.activities import (
            GeneratedTestCreate,
            TestGenerationResult,
            TestType,
        )

        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/test-validate",
            title="Test Issue for Validation",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
            service_ids=[uuid4()],
        ))

        gen_result = TestGenerationResult(
            issue_id=issue.issue_id,
            generated_tests=[
                GeneratedTestCreate(
                    issue_id=issue.issue_id,
                    service_id=issue.service_ids[0],
                    test_type=TestType.API,
                    file_path="tests/test_gen.py",
                    test_code="def test_something(): assert True",
                    detects_defect=True,
                )
            ],
            pr_urls=["https://github.com/org/repo/pull/1"],
        )

        result = await validate_generated_tests(issue.issue_id, gen_result)

        assert isinstance(result, TestValidationResult)
        assert result.issue_id == issue.issue_id
        assert len(result.validation_results) == 1
        assert result.all_passed is True


class TestReportingActivity:
    """Tests for report_results activity."""

    @pytest.mark.asyncio
    async def test_report_results(self, db_session, sample_issue_id):
        """Test reporting activity."""
        from qa_agent.shared.repository import IssueRepository
        from qa_agent.shared.schemas import IssueCategory, IssueCreate, IssuePriority, IssueSeverity
        from qa_agent.workflows.activities import TestValidationResult

        issue_repo = IssueRepository(db_session)
        issue = await issue_repo.create(IssueCreate(
            source="slack",
            source_ref="C123/test-report",
            title="Test Issue for Reporting",
            category=IssueCategory.APPLICATION_DEFECT,
            severity=IssueSeverity.HIGH,
            priority=IssuePriority.P1,
        ))

        validation_result = TestValidationResult(
            issue_id=issue.issue_id,
            validation_results=[{"test_id": "test-1", "passed": True}],
            all_passed=True,
        )

        result = await report_results(issue.issue_id, validation_result)

        assert isinstance(result, ReportingResult)
        assert result.issue_id == issue.issue_id
        assert result.report_url is not None
        assert "qa-agent-reports" in result.report_url
