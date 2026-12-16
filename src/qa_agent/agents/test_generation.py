"""Test Generation Agent - Creates missing regression tests."""

from uuid import UUID, uuid4

from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import GeneratedTestResponse, TestType


class TestGenerationAgent(BaseAgent):
    """Agent responsible for generating missing regression tests."""

    def __init__(self):
        super().__init__("test_generation", max_retries=2)

    def get_required_tools(self) -> list[str]:
        return ["llm_test_generator", "github_repo_inspector", "pr_creator"]

    async def execute(self, state: AgentState) -> AgentState:
        """Generate missing tests for identified coverage gaps."""
        state.update_agent(self.name)

        if not state.issue_data or not state.coverage_gaps:
            state.add_error(self.name, "Missing issue data or coverage gaps")
            return state

        issue = state.issue_data
        gaps = state.coverage_gaps

        generated = []

        for gap in gaps:
            # Generate test for each gap
            test = await self._generate_test_for_gap(issue, gap)
            if test:
                generated.append(test)

        state.generated_tests = generated

        # Create PRs for generated tests (if enabled)
        pr_urls = []
        if generated:
            pr_urls = await self._create_prs(generated)

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["test_generation"] = {
            "generated_count": len(generated),
            "pr_urls": pr_urls,
            "by_type": self._count_by_type(generated),
        }

        return state

    async def _generate_test_for_gap(self, issue, gap: dict) -> GeneratedTestResponse | None:
        """Generate a test for a specific coverage gap."""
        # Placeholder - would use LLM to generate test code
        gap_type = gap.get("type", "unknown")
        service_id = UUID(gap.get("service_id", "00000000-0000-0000-0000-000000000000"))

        if gap_type == "missing_endpoint_test":
            endpoint = gap.get("endpoint", "/unknown")
            test_code = self._generate_api_test(endpoint, issue.error_message)
            test_type = TestType.API
            file_path = f"tests/api/test_{endpoint.replace('/', '_').strip('_')}.py"

        elif gap_type == "missing_error_scenario":
            error = gap.get("error", "unknown error")
            test_code = self._generate_error_test(error, issue.endpoints[0] if issue.endpoints else "/unknown")
            test_type = TestType.API
            file_path = f"tests/api/test_error_{error[:30].replace(' ', '_')}.py"

        else:
            test_code = "# Generated test placeholder\nassert True"
            test_type = TestType.API
            file_path = f"tests/generated/test_gap_{gap.get('id', 'unknown')}.py"

        return GeneratedTestResponse(
            id=uuid4(),
            issue_id=issue.issue_id,
            service_id=service_id,
            test_type=test_type,
            file_path=file_path,
            test_code=test_code,
            detects_defect=True,
        )

    def _generate_api_test(self, endpoint: str, error_message: str | None) -> str:
        """Generate API test code."""
        return f'''"""
Generated regression test for {endpoint}
Detects: {error_message or "reported issue"}
"""

import pytest
import httpx


@pytest.mark.regression
@pytest.mark.generated
async def test_{endpoint.replace('/', '_').strip('_')}_regression():
    """Regression test for {endpoint}."""
    base_url = "http://localhost:8080"  # Would be configured per environment

    async with httpx.AsyncClient(base_url=base_url) as client:
        response = await client.get("{endpoint}")

        # Basic assertions
        assert response.status_code == 200
        assert response.json() is not None

        # TODO: Add specific assertions based on the reported defect
        # Example: assert "error" not in response.text.lower()
'''

    def _generate_error_test(self, error: str, endpoint: str) -> str:
        """Generate error scenario test code."""
        return f'''"""
Generated error scenario test for {error}
"""

import pytest
import httpx


@pytest.mark.regression
@pytest.mark.generated
async def test_error_scenario_{error[:30].replace(' ', '_')}():
    """Test that {error} is properly handled."""
    base_url = "http://localhost:8080"

    async with httpx.AsyncClient(base_url=base_url) as client:
        # Trigger the error condition
        response = await client.get("{endpoint}")

        # Verify error is handled gracefully
        assert response.status_code in (400, 404, 500)

        # TODO: Add specific error validation
'''

    async def _create_prs(self, tests: list[GeneratedTestResponse]) -> list[str]:
        """Create GitHub PRs for generated tests."""
        # Placeholder - would use GitHub API to create PRs
        return [f"https://github.com/org/repo/pull/{i}" for i in range(len(tests))]

    def _count_by_type(self, tests: list[GeneratedTestResponse]) -> dict:
        """Count generated tests by type."""
        counts = {}
        for t in tests:
            counts[t.test_type.value] = counts.get(t.test_type.value, 0) + 1
        return counts
