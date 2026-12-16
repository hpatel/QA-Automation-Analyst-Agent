"""Test Analysis Agent - Discovers existing tests and identifies coverage gaps."""


from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import TestInfo, TestType


class TestAnalysisAgent(BaseAgent):
    """Agent responsible for discovering existing tests and identifying coverage gaps."""

    def __init__(self):
        super().__init__("test_analysis", max_retries=2)

    def get_required_tools(self) -> list[str]:
        return ["github_repo_search", "test_discovery", "coverage_analyzer"]

    async def execute(self, state: AgentState) -> AgentState:
        """Discover existing tests and identify coverage gaps."""
        state.update_agent(self.name)

        if not state.issue_data or not state.affected_services:
            state.add_error(self.name, "Missing issue data or affected services")
            return state

        issue = state.issue_data
        services = state.affected_services

        all_tests = []
        all_gaps = []

        for service in services:
            # Discover tests in service repository
            tests = await self._discover_tests(service)
            all_tests.extend(tests)

            # Analyze coverage for affected endpoints/functionality
            gaps = await self._analyze_coverage(service, issue, tests)
            all_gaps.extend(gaps)

        state.existing_tests = all_tests
        state.coverage_gaps = all_gaps

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["test_analysis"] = {
            "total_tests_found": len(all_tests),
            "by_type": self._count_by_type(all_tests),
            "coverage_gaps": len(all_gaps),
            "gaps_by_service": self._count_gaps_by_service(all_gaps),
        }

        return state

    async def _discover_tests(self, service) -> list[TestInfo]:
        """Discover existing tests for a service."""
        # Placeholder - would search GitHub repo for test files
        return []

    async def _analyze_coverage(
        self, service, issue, tests: list[TestInfo]
    ) -> list[dict]:
        """Analyze test coverage for the reported issue."""
        gaps = []

        # Check if endpoints have tests
        for endpoint in issue.endpoints:
            has_test = any(
                endpoint in (t.endpoint or "") for t in tests if t.test_type == TestType.API
            )
            if not has_test:
                gaps.append({
                    "service_id": str(service.service_id),
                    "type": "missing_endpoint_test",
                    "endpoint": endpoint,
                    "description": f"No API test found for {endpoint}",
                    "priority": "high",
                })

        # Check for error scenario tests
        if issue.error_message:
            has_error_test = any(
                "error" in (t.name or "").lower() or "exception" in (t.name or "").lower()
                for t in tests
            )
            if not has_error_test:
                gaps.append({
                    "service_id": str(service.service_id),
                    "type": "missing_error_scenario",
                    "error": issue.error_message,
                    "description": f"No test for error scenario: {issue.error_message}",
                    "priority": "high",
                })

        return gaps

    def _count_by_type(self, tests: list[TestInfo]) -> dict:
        """Count tests by type."""
        counts = {}
        for t in tests:
            counts[t.test_type.value] = counts.get(t.test_type.value, 0) + 1
        return counts

    def _count_gaps_by_service(self, gaps: list[dict]) -> dict:
        """Count gaps by service."""
        counts = {}
        for g in gaps:
            svc = g.get("service_id", "unknown")
            counts[svc] = counts.get(svc, 0) + 1
        return counts
