"""Integration tests for LangGraph agents."""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime

from qa_agent.agents.state import AgentState
from qa_agent.agents.triage import TriageAgent
from qa_agent.agents.investigation import InvestigationAgent
from qa_agent.agents.dependency_discovery import DependencyDiscoveryAgent
from qa_agent.agents.environment import EnvironmentAgent
from qa_agent.agents.reproduction import ReproductionAgent
from qa_agent.agents.test_analysis import TestAnalysisAgent
from qa_agent.agents.test_generation import TestGenerationAgent
from qa_agent.agents.test_validation import TestValidationAgent
from qa_agent.agents.reporting import ReportingAgent
from qa_agent.shared.schemas import (
    IssueCategory,
    IssueData,
    IssuePriority,
    IssueSeverity,
    ServiceInfo,
    TestType,
    GeneratedTestResponse,
)


@pytest.fixture
def sample_issue_data():
    """Create sample issue data."""
    return IssueData(
        issue_id=uuid4(),
        source="slack",
        source_ref="C123/1234567890.123456",
        title="API returning 500 on /users endpoint",
        description="Users reporting 500 errors when fetching user list",
        category=IssueCategory.API_SERVICE_DEFECT,
        severity=IssueSeverity.HIGH,
        priority=IssuePriority.P1,
        environment="staging",
        error_message="Internal Server Error",
        endpoints=["/api/v1/users"],
        reproduction_info="Call GET /api/v1/users with valid token",
        application_ids=[uuid4()],
        service_ids=[uuid4()],
    )


@pytest.fixture
def sample_agent_state(sample_issue_data):
    """Create sample agent state."""
    return AgentState(
        issue_id=sample_issue_data.issue_id,
        correlation_id=uuid4(),
        workflow_id="test-workflow-123",
        issue_data=sample_issue_data,
    )


class TestTriageAgent:
    """Tests for TriageAgent."""

    @pytest.mark.asyncio
    async def test_execute_classifies_issue(self, sample_agent_state):
        """Test triage agent classifies issue."""
        agent = TriageAgent()
        result = await agent.execute(sample_agent_state)
        
        assert result.current_agent == "triage"
        assert result.investigation_findings is not None
        assert "triage" in result.investigation_findings
        triage = result.investigation_findings["triage"]
        assert "category" in triage
        assert "severity" in triage
        assert "priority" in triage
        assert "investigation_scope" in triage

    @pytest.mark.asyncio
    async def test_execute_preserves_existing_classification(self, sample_agent_state):
        """Test triage preserves existing classification from intake."""
        agent = TriageAgent()
        result = await agent.execute(sample_agent_state)
        
        triage = result.investigation_findings["triage"]
        assert triage["category"] == "api_service_defect"
        assert triage["severity"] == "high"
        assert triage["priority"] == "P1"
        assert triage["source"] == "intake"


class TestInvestigationAgent:
    """Tests for InvestigationAgent."""

    @pytest.mark.asyncio
    async def test_execute_gathers_findings(self, sample_agent_state):
        """Test investigation agent gathers findings."""
        agent = InvestigationAgent()
        result = await agent.execute(sample_agent_state)
        
        assert result.current_agent == "investigation"
        assert "investigation" in result.investigation_findings
        investigation = result.investigation_findings["investigation"]
        assert "slack_analysis" in investigation
        assert "jira_tickets" in investigation
        assert "confluence_docs" in investigation
        assert "github_changes" in investigation
        assert "gcp_logs" in investigation
        assert "deployment_history" in investigation
        assert "root_cause_hypothesis" in investigation


class TestDependencyDiscoveryAgent:
    """Tests for DependencyDiscoveryAgent."""

    @pytest.mark.asyncio
    async def test_execute_discovers_services(self, sample_agent_state):
        """Test dependency discovery agent."""
        agent = DependencyDiscoveryAgent()
        result = await agent.execute(sample_agent_state)
        
        assert result.current_agent == "dependency_discovery"
        assert "dependency_discovery" in result.investigation_findings
        deps = result.investigation_findings["dependency_discovery"]
        assert "directly_affected" in deps
        assert "total_affected" in deps
        assert "child_workflows_needed" in deps
        assert "services" in deps


class TestEnvironmentAgent:
    """Tests for EnvironmentAgent."""

    @pytest.mark.asyncio
    async def test_execute_selects_environment(self, sample_agent_state):
        """Test environment agent selects environment."""
        agent = EnvironmentAgent()
        result = await agent.execute(sample_agent_state)
        
        assert result.current_agent == "environment"
        assert result.environment is not None
        assert "environment" in result.investigation_findings
        env = result.investigation_findings["environment"]
        assert "selected" in env
        assert "compatibility_score" in env
        assert "reasoning" in env


class TestReproductionAgent:
    """Tests for ReproductionAgent."""

    @pytest.mark.asyncio
    async def test_execute_attempts_reproduction(self, sample_agent_state):
        """Test reproduction agent."""
        # Add environment to state
        from qa_agent.shared.schemas import EnvironmentProfile
        sample_agent_state.environment = EnvironmentProfile(
            environment_id=uuid4(),
            name="staging",
            type="staging",
            automation_capabilities={"playwright": True, "pytest": True},
        )
        
        agent = ReproductionAgent()
        result = await agent.execute(sample_agent_state)
        
        assert result.current_agent == "reproduction"
        assert result.reproduction_result is not None
        assert "reproduction" in result.investigation_findings
        repro = result.investigation_findings["reproduction"]
        assert "reproduced" in repro
        assert "methods_attempted" in repro


class TestTestAnalysisAgent:
    """Tests for TestAnalysisAgent."""

    @pytest.mark.asyncio
    async def test_execute_analyzes_tests(self, sample_agent_state):
        """Test test analysis agent."""
        # Add affected services
        sample_agent_state.affected_services = [
            ServiceInfo(
                service_id=uuid4(),
                name="user-api",
                application_id=uuid4(),
                endpoints=["/api/v1/users"],
            )
        ]
        
        agent = TestAnalysisAgent()
        result = await agent.execute(sample_agent_state)
        
        assert result.current_agent == "test_analysis"
        assert "test_analysis" in result.investigation_findings
        analysis = result.investigation_findings["test_analysis"]
        assert "total_tests_found" in analysis
        assert "coverage_gaps" in analysis


class TestTestGenerationAgent:
    """Tests for TestGenerationAgent."""

    @pytest.mark.asyncio
    async def test_execute_generates_tests(self, sample_agent_state):
        """Test test generation agent."""
        # Add coverage gaps
        sample_agent_state.coverage_gaps = [
            {
                "service_id": str(uuid4()),
                "type": "missing_endpoint_test",
                "endpoint": "/api/v1/users",
                "description": "No API test found for /api/v1/users",
                "priority": "high",
            }
        ]
        
        agent = TestGenerationAgent()
        result = await agent.execute(sample_agent_state)
        
        assert result.current_agent == "test_generation"
        assert len(result.generated_tests) == 1
        assert "test_generation" in result.investigation_findings
        gen = result.investigation_findings["test_generation"]
        assert gen["generated_count"] == 1


class TestTestValidationAgent:
    """Tests for TestValidationAgent."""

    @pytest.mark.asyncio
    async def test_execute_validates_tests(self, sample_agent_state):
        """Test test validation agent."""
        from qa_agent.shared.schemas import GeneratedTestResponse, TestType
        
        # Add generated tests
        sample_agent_state.generated_tests = [
            GeneratedTestResponse(
                id=uuid4(),
                issue_id=sample_agent_state.issue_id,
                service_id=uuid4(),
                test_type=TestType.API,
                file_path="tests/api/test_users.py",
                test_code="def test_get_users(): assert True",
                detects_defect=True,
                execution_id=None,
            )
        ]
        
        agent = TestValidationAgent()
        result = await agent.execute(sample_agent_state)
        
        assert result.current_agent == "test_validation"
        assert len(result.validation_results) == 1
        assert "test_validation" in result.investigation_findings
        val = result.investigation_findings["test_validation"]
        assert val["total_validated"] == 1
        assert "all_passed" in val


class TestReportingAgent:
    """Tests for ReportingAgent."""

    @pytest.mark.asyncio
    async def test_execute_generates_report(self, sample_agent_state):
        """Test reporting agent."""
        # Populate required investigation findings
        sample_agent_state.investigation_findings = {
            "triage": {"category": "api_service_defect", "severity": "high"},
            "investigation": {"root_cause_hypothesis": "Test hypothesis"},
            "reproduction": {"reproduced": True},
            "test_validation": {"all_passed": True},
        }
        
        agent = ReportingAgent()
        result = await agent.execute(sample_agent_state)
        
        assert result.current_agent == "reporting"
        assert result.report is not None
        assert "reporting" in result.investigation_findings
        reporting = result.investigation_findings["reporting"]
        assert "report_url" in reporting
        assert "summary" in reporting


class TestAgentObservability:
    """Tests for agent observability features."""

    @pytest.mark.asyncio
    async def test_agent_state_records_events(self, sample_agent_state):
        """Test that agent state records events properly."""
        sample_agent_state.record_agent_event(
            agent="test_agent",
            event_type="start",
            model="gemini-1.5-pro",
            model_version="1.0",
            prompt_version="1.0",
            duration_ms=100,
            tokens_input=100,
            tokens_output=50,
            tokens_total=150,
            decision="test_decision",
            metadata={"key": "value"},
        )
        
        assert len(sample_agent_state.agent_events) == 1
        event = sample_agent_state.agent_events[0]
        assert event["agent"] == "test_agent"
        assert event["event_type"] == "start"
        assert event["model"] == "gemini-1.5-pro"
        assert event["duration_ms"] == 100
        assert event["tokens_input"] == 100
        assert event["tokens_output"] == 50
        assert event["tokens_total"] == 150
        assert event["decision"] == "test_decision"
        assert event["metadata"]["key"] == "value"
        assert event["workflow_id"] == sample_agent_state.workflow_id
        assert event["issue_id"] == str(sample_agent_state.issue_id)

    @pytest.mark.asyncio
    async def test_agent_state_token_usage_accumulation(self, sample_agent_state):
        """Test that token usage accumulates correctly."""
        sample_agent_state.record_agent_event(
            agent="agent1",
            event_type="start",
            tokens_input=100,
            tokens_output=50,
            tokens_total=150,
        )
        sample_agent_state.record_agent_event(
            agent="agent2",
            event_type="start",
            tokens_input=200,
            tokens_output=100,
            tokens_total=300,
        )
        
        assert sample_agent_state.token_usage["input"] == 300
        assert sample_agent_state.token_usage["output"] == 150
        assert sample_agent_state.token_usage["total"] == 450

    @pytest.mark.asyncio
    async def test_agent_state_duration_accumulation(self, sample_agent_state):
        """Test that duration accumulates correctly."""
        sample_agent_state.record_agent_event(
            agent="agent1",
            event_type="start",
            duration_ms=100,
        )
        sample_agent_state.record_agent_event(
            agent="agent2",
            event_type="start",
            duration_ms=200,
        )
        
        assert sample_agent_state.total_duration_ms == 300

    @pytest.mark.asyncio
    async def test_agent_state_observability_summary(self, sample_agent_state):
        """Test observability summary generation."""
        sample_agent_state.record_agent_event(
            agent="agent1",
            event_type="start",
            duration_ms=100,
            tokens_input=100,
            tokens_output=50,
            tokens_total=150,
        )
        sample_agent_state.record_agent_event(
            agent="agent2",
            event_type="success",
            duration_ms=200,
            tokens_input=200,
            tokens_output=100,
            tokens_total=300,
        )
        sample_agent_state.add_error("agent1", "test error")
        sample_agent_state.increment_retry("agent1")
        
        summary = sample_agent_state.get_observability_summary()
        
        assert summary["workflow_id"] == sample_agent_state.workflow_id
        assert summary["issue_id"] == str(sample_agent_state.issue_id)
        assert summary["total_events"] == 2
        assert summary["total_duration_ms"] == 300
        assert summary["token_usage"]["input"] == 300
        assert summary["token_usage"]["output"] == 150
        assert summary["token_usage"]["total"] == 450
        assert set(summary["agents_executed"]) == {"agent1", "agent2"}
        assert summary["errors"] == 1
        assert summary["retries"] == 1


class TestBaseAgentObservability:
    """Tests for base agent observability."""

    @pytest.mark.asyncio
    async def test_base_agent_records_events(self, sample_agent_state):
        """Test that base agent records events during execution."""
        from qa_agent.agents.base import BaseAgent
        
        class TestAgent(BaseAgent):
            async def execute(self, state: AgentState) -> AgentState:
                state.record_agent_event(
                    agent=self.name,
                    event_type="custom",
                    decision="test",
                )
                return state
        
        agent = TestAgent("test_agent", max_retries=1)
        result = await agent.run_with_retry(sample_agent_state)
        
        assert len(result.agent_events) >= 2  # start + success
        events = {e["event_type"] for e in result.agent_events}
        assert "start" in events
        assert "success" in events
        
        # Check event details
        start_event = next(e for e in result.agent_events if e["event_type"] == "start")
        assert start_event["agent"] == "test_agent"
        assert start_event["model"] == "gemini-1.5-pro"
        assert start_event["model_version"] == "1.0"
        assert start_event["prompt_version"] == "1.0"

    @pytest.mark.asyncio
    async def test_base_agent_records_retry_events(self, sample_agent_state):
        """Test that base agent records retry events on failure."""
        from qa_agent.agents.base import BaseAgent
        
        class FailingAgent(BaseAgent):
            def __init__(self):
                super().__init__("failing_agent", max_retries=2)
                self.attempts = 0
            
            async def execute(self, state: AgentState) -> AgentState:
                self.attempts += 1
                if self.attempts < 2:
                    raise ValueError("Simulated failure")
                return state
        
        agent = FailingAgent()
        result = await agent.run_with_retry(sample_agent_state)
        
        # Should have start, retry, success events
        events = {e["event_type"] for e in result.agent_events}
        assert "start" in events
        assert "retry" in events
        assert "success" in events
        
        retry_event = next(e for e in result.agent_events if e["event_type"] == "retry")
        assert retry_event["decision"] == "retry_1"
        assert retry_event["metadata"]["error"] == "Simulated failure"

    @pytest.mark.asyncio
    async def test_base_agent_records_failure_after_max_retries(self, sample_agent_state):
        """Test that base agent records failure event after max retries."""
        from qa_agent.agents.base import BaseAgent
        
        class AlwaysFailingAgent(BaseAgent):
            def __init__(self):
                super().__init__("always_failing", max_retries=1)
            
            async def execute(self, state: AgentState) -> AgentState:
                raise ValueError("Simulated failure")
        
        agent = AlwaysFailingAgent()
        
        with pytest.raises(ValueError, match="Simulated failure"):
            await agent.run_with_retry(sample_agent_state)
        
        events = {e["event_type"] for e in sample_agent_state.agent_events}
        assert "start" in events
        assert "failure" in events
        
        failure_event = next(e for e in sample_agent_state.agent_events if e["event_type"] == "failure")
        assert failure_event["decision"] == "max_retries_exceeded"
        assert failure_event["metadata"]["error"] == "Simulated failure"