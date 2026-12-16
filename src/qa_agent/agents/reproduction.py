"""Reproduction Agent - Creates and executes reproduction scenarios."""


from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import ReproductionResult, TestType


class ReproductionAgent(BaseAgent):
    """Agent responsible for reproducing defects in the selected environment."""

    def __init__(self):
        super().__init__("reproduction", max_retries=3)

    def get_required_tools(self) -> list[str]:
        return ["api_test_runner", "ui_test_runner", "db_validator", "event_validator"]

    async def execute(self, state: AgentState) -> AgentState:
        """Execute reproduction tests in the selected environment."""
        state.update_agent(self.name)

        if not state.issue_data or not state.environment:
            state.add_error(self.name, "Missing issue data or environment")
            return state

        issue = state.issue_data
        env = state.environment

        # Determine reproduction strategy based on issue category
        reproduction_results = []

        # API reproduction
        if issue.category in ("api_service_defect", "application_defect", "integration_issue"):
            api_result = await self._reproduce_api(issue, env)
            reproduction_results.append(api_result)

        # UI reproduction
        if issue.category in ("application_defect",) and issue.endpoints:
            ui_result = await self._reproduce_ui(issue, env)
            reproduction_results.append(ui_result)

        # Database validation
        if issue.category == "data_integrity_issue":
            db_result = await self._validate_database(issue, env)
            reproduction_results.append(db_result)

        # Event-driven workflow validation
        if issue.category == "integration_issue":
            event_result = await self._validate_events(issue, env)
            reproduction_results.append(event_result)

        # Aggregate results
        reproduced = any(r.reproduced for r in reproduction_results)
        all_steps = []
        all_evidence = {}

        for r in reproduction_results:
            all_steps.extend(r.reproduction_steps)
            all_evidence.update(r.evidence)

        result = ReproductionResult(
            reproduced=reproduced,
            reproduction_steps=all_steps,
            evidence=all_evidence,
            error_details=reproduction_results[0].error_details if reproduction_results else None,
        )

        state.reproduction_result = result

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["reproduction"] = {
            "reproduced": reproduced,
            "methods_attempted": [r.test_type.value for r in reproduction_results],
            "evidence_collected": list(all_evidence.keys()),
        }

        return state

    async def _reproduce_api(self, issue, env) -> ReproductionResult:
        """Reproduce via API tests."""
        # Placeholder - would use test execution framework
        steps = [
            f"Deploy test harness to {env.name}",
            f"Execute API calls to {issue.endpoints}",
            "Validate response codes and payloads",
        ]

        return ReproductionResult(
            reproduced=False,  # Placeholder
            test_type=TestType.API,
            reproduction_steps=steps,
            evidence={"api_logs": "", "responses": ""},
        )

    async def _reproduce_ui(self, issue, env) -> ReproductionResult:
        """Reproduce via UI tests (Playwright)."""
        steps = [
            f"Launch browser against {env.name}",
            "Navigate to affected pages",
            "Execute user workflow",
            "Capture screenshots on failure",
        ]

        return ReproductionResult(
            reproduced=False,
            test_type=TestType.UI,
            reproduction_steps=steps,
            evidence={"screenshots": "", "traces": ""},
        )

    async def _validate_database(self, issue, env) -> ReproductionResult:
        """Validate database state."""
        steps = [
            "Connect to environment database",
            "Run data integrity queries",
            "Compare with expected state",
        ]

        return ReproductionResult(
            reproduced=False,
            test_type=TestType.DATABASE,
            reproduction_steps=steps,
            evidence={"query_results": ""},
        )

    async def _validate_events(self, issue, env) -> ReproductionResult:
        """Validate event-driven workflows."""
        steps = [
            "Trigger event producers",
            "Verify event consumption",
            "Check downstream processing",
        ]

        return ReproductionResult(
            reproduced=False,
            test_type=TestType.EVENT,
            reproduction_steps=steps,
            evidence={"event_logs": ""},
        )
