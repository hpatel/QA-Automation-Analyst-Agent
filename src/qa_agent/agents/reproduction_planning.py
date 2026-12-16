"""Reproduction Planning Agent - Converts investigation findings into executable reproduction steps."""

from dataclasses import dataclass
from uuid import uuid4

from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import (
    IssueCategory,
    IssueData,
    ReproductionPlan,
    ReproductionStep,
    TestType,
)


@dataclass
class ReproductionPlanResult:
    """Result of reproduction planning."""
    plan: ReproductionPlan
    requires_approval: bool
    approval_reason: str | None = None


class ReproductionPlanningAgent(BaseAgent):
    """Agent responsible for creating structured reproduction plans from investigation findings."""

    def __init__(self):
        super().__init__("reproduction_planning", max_retries=2)

    def get_required_tools(self) -> list[str]:
        return ["knowledge_retrieval", "registry_query", "procedure_lookup"]

    async def execute(self, state: AgentState) -> AgentState:
        """Create a structured reproduction plan from investigation findings."""
        state.update_agent(self.name)

        if not state.issue_data or not state.investigation_findings:
            state.add_error(self.name, "Missing issue data or investigation findings")
            return state

        issue = state.issue_data
        findings = state.investigation_findings

        # Create reproduction plan based on issue category and findings
        plan = await self._create_reproduction_plan(issue, findings)

        # Check if plan requires human approval
        requires_approval, reason = self._check_approval_required(plan, issue)

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["reproduction_plan"] = {
            "plan_id": str(plan.plan_id),
            "steps": [
                {
                    "step_id": str(step.step_id),
                    "type": step.type.value,
                    "description": step.description,
                    "endpoint": step.endpoint,
                    "method": step.method,
                    "payload": step.payload,
                    "expected_status": step.expected_status,
                    "expected_response": step.expected_response,
                    "ui_actions": step.ui_actions,
                    "assertions": step.assertions,
                    "prerequisites": step.prerequisites,
                    "cleanup": step.cleanup,
                    "requires_approval": step.requires_approval,
                    "approval_reason": step.approval_reason,
                }
                for step in plan.steps
            ],
            "requires_approval": requires_approval,
            "approval_reason": reason,
            "estimated_duration_minutes": plan.estimated_duration_minutes,
            "prerequisites": plan.prerequisites,
            "cleanup": plan.cleanup,
        }

        if requires_approval:
            state.human_approval_needed = True
            state.human_approval_response = None

        return state

    async def _create_reproduction_plan(self, issue: IssueData, findings: dict) -> "ReproductionPlan":
        """Create a reproduction plan based on issue category and findings."""
        from qa_agent.shared.schemas import ReproductionPlan

        steps = []

        # Add common setup steps
        steps.append(ReproductionStep(
            step_id=uuid4(),
            type=TestType.API,
            description="Verify environment connectivity and health",
            endpoint="/health",
            method="GET",
            expected_status=200,
            prerequisites=["environment_ready"],
            cleanup=[],
        ))

        # Category-specific steps
        if issue.category == IssueCategory.API_SERVICE_DEFECT:
            steps.extend(self._create_api_reproduction_steps(issue, findings))
        elif issue.category == IssueCategory.APPLICATION_DEFECT:
            steps.extend(self._create_ui_reproduction_steps(issue, findings))
        elif issue.category == IssueCategory.DATA_INTEGRITY_ISSUE:
            steps.extend(self._create_database_reproduction_steps(issue, findings))
        elif issue.category == IssueCategory.INTEGRATION_ISSUE:
            steps.extend(self._create_integration_reproduction_steps(issue, findings))
        elif issue.category == IssueCategory.PERFORMANCE_ISSUE:
            steps.extend(self._create_performance_reproduction_steps(issue, findings))

        # Add validation steps
        steps.append(ReproductionStep(
            step_id=uuid4(),
            type=TestType.API,
            description="Verify issue is reproduced",
            endpoint="/health",
            method="GET",
            expected_status=200,
            assertions=["issue_reproduced == true"],
            prerequisites=["reproduction_steps_completed"],
            cleanup=["reset_test_data"],
        ))

        return ReproductionPlan(
            plan_id=uuid4(),
            issue_id=issue.issue_id,
            steps=steps,
            estimated_duration_minutes=len(steps) * 5,
            prerequisites=["environment_ready", "test_data_prepared"],
            cleanup=["reset_test_data", "restore_database_state"],
        )

    def _create_api_reproduction_steps(self, issue: IssueData, findings: dict) -> list:
        """Create API reproduction steps."""
        from qa_agent.shared.schemas import ReproductionStep, TestType
        steps = []

        for endpoint in issue.endpoints:
            steps.append(ReproductionStep(
                step_id=uuid4(),
                type=TestType.API,
                description=f"Reproduce issue on {endpoint}",
                endpoint=endpoint,
                method="GET",  # Would be determined from findings
                payload={},
                expected_status=500,  # Based on error_message
                expected_response={"error": issue.error_message},
                assertions=[
                    "status_code == 500",
                    f"'{issue.error_message}' in response.text",
                ],
                prerequisites=["environment_ready"],
                cleanup=[],
            ))

        return steps

    def _create_ui_reproduction_steps(self, issue: IssueData, findings: dict) -> list:
        """Create UI reproduction steps."""
        from qa_agent.shared.schemas import ReproductionStep, TestType
        steps = []

        steps.append(ReproductionStep(
            step_id=uuid4(),
            type=TestType.UI,
            description="Navigate to affected page and reproduce issue",
            ui_actions=[
                {"action": "navigate", "url": issue.endpoints[0] if issue.endpoints else "/"},
                {"action": "click", "selector": "[data-testid='submit-button']"},
                {"action": "wait_for", "selector": "[data-testid='error-message']"},
            ],
            assertions=[
                "error_message_visible == true",
                f"'{issue.error_message}' in error_text",
            ],
            prerequisites=["environment_ready", "browser_launched"],
            cleanup=["close_browser"],
        ))

        return steps

    def _create_database_reproduction_steps(self, issue: IssueData, findings: dict) -> list:
        """Create database validation steps."""
        from qa_agent.shared.schemas import ReproductionStep, TestType
        steps = []

        steps.append(ReproductionStep(
            step_id=uuid4(),
            type=TestType.DATABASE,
            description="Validate data integrity",
            endpoint="",
            method="",
            assertions=[
                "data_integrity_check_passed == true",
                "no_orphaned_records == true",
            ],
            prerequisites=["environment_ready", "database_accessible"],
            cleanup=[],
        ))

        return steps

    def _create_integration_reproduction_steps(self, issue: IssueData, findings: dict) -> list:
        """Create integration workflow reproduction steps."""
        from qa_agent.shared.schemas import ReproductionStep, TestType
        steps = []

        steps.append(ReproductionStep(
            step_id=uuid4(),
            type=TestType.EVENT,
            description="Trigger and verify event-driven workflow",
            endpoint="/api/events/trigger",
            method="POST",
            payload={"event_type": "test_event"},
            expected_status=202,
            assertions=[
                "event_published == true",
                "downstream_processed == true",
            ],
            prerequisites=["environment_ready", "event_system_ready"],
            cleanup=["clear_test_events"],
        ))

        return steps

    def _create_performance_reproduction_steps(self, issue: IssueData, findings: dict) -> list:
        """Create performance reproduction steps."""
        from qa_agent.shared.schemas import ReproductionStep, TestType
        steps = []

        steps.append(ReproductionStep(
            step_id=uuid4(),
            type=TestType.API,
            description="Measure API response time under load",
            endpoint=issue.endpoints[0] if issue.endpoints else "/api/health",
            method="GET",
            payload={},
            expected_status=200,
            assertions=[
                "response_time_ms < 500",
                "p95_response_time_ms < 1000",
            ],
            prerequisites=["environment_ready", "load_generator_ready"],
            cleanup=["stop_load_generator"],
        ))

        return steps

    def _check_approval_required(self, plan: "ReproductionPlan", issue: IssueData) -> tuple[bool, str | None]:
        """Check if reproduction plan requires human approval."""
        # Require approval for:
        # - Steps that modify production data
        # - Steps that require elevated permissions
        # - Steps that could affect other users
        # - Performance tests that generate load

        for step in plan.steps:
            if step.requires_approval:
                return True, step.approval_reason

            # Check for potentially destructive operations
            if step.type in (TestType.DATABASE, TestType.EVENT):
                if "delete" in step.description.lower() or "modify" in step.description.lower():
                    return True, f"Step '{step.description}' may modify data"

            # Performance tests
            if issue.category == "performance_issue":
                return True, "Performance test may generate significant load"

        return False, None
