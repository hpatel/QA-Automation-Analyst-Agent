"""Environment Agent - Selects and prepares QA/integration environments."""

from uuid import UUID

from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import EnvironmentProfile


class EnvironmentAgent(BaseAgent):
    """Agent responsible for selecting and preparing test environments."""

    def __init__(self):
        super().__init__("environment", max_retries=2)

    def get_required_tools(self) -> list[str]:
        return ["registry_query", "environment_health_check", "config_validator"]

    async def execute(self, state: AgentState) -> AgentState:
        """Select the best compatible environment for testing."""
        state.update_agent(self.name)

        if not state.issue_data:
            state.add_error(self.name, "No issue data provided")
            return state

        issue = state.issue_data
        affected_services = state.affected_services or []

        # Get available environments from registry
        environments = await self._get_available_environments()

        # Score environments based on compatibility
        scored = []
        for env in environments:
            score = await self._score_environment(env, issue, affected_services)
            scored.append((score, env))

        # Select best environment
        scored.sort(key=lambda x: x[0], reverse=True)

        if not scored:
            state.add_error(self.name, "No suitable environments found")
            return state

        best_score, best_env = scored[0]

        if best_score < 0.5:
            state.add_error(self.name, f"Best environment compatibility low: {best_score}")
            # Still proceed with best available

        state.environment = best_env

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["environment"] = {
            "selected": best_env.name,
            "type": best_env.type,
            "compatibility_score": best_score,
            "reasoning": self._explain_selection(best_env, issue, affected_services),
            "alternatives": [
                {"name": e.name, "score": s, "type": e.type}
                for s, e in scored[1:4]
            ],
        }

        return state

    async def _get_available_environments(self) -> list[EnvironmentProfile]:
        """Get available QA/integration environments from registry."""
        # Placeholder - would query registry database
        return [
            EnvironmentProfile(
                environment_id=UUID("11111111-1111-1111-1111-111111111111"),
                name="staging",
                type="staging",
                application_versions={},
                service_versions={},
                health_checks={"api": "/health"},
                automation_capabilities={"playwright": True, "pytest": True},
            ),
            EnvironmentProfile(
                environment_id=UUID("22222222-2222-2222-2222-222222222222"),
                name="integration",
                type="integration",
                application_versions={},
                service_versions={},
                health_checks={"api": "/health"},
                automation_capabilities={"playwright": True, "pytest": True},
            ),
        ]

    async def _score_environment(
        self, env: EnvironmentProfile, issue, affected_services: list
    ) -> float:
        """Score environment compatibility (0-1)."""
        score = 0.0

        # Base score for being active QA/integration env
        if env.type in ("qa", "integration", "staging"):
            score += 0.3

        # Check automation capabilities
        if env.automation_capabilities.get("pytest"):
            score += 0.2
        if env.automation_capabilities.get("playwright"):
            score += 0.2

        # Check health checks
        if env.health_checks:
            score += 0.1

        # Version compatibility (would check actual versions)
        score += 0.2

        return min(score, 1.0)

    def _explain_selection(
        self, env: EnvironmentProfile, issue, affected_services: list
    ) -> str:
        """Explain why this environment was selected."""
        reasons = [
            f"Environment type: {env.type}",
            f"Automation: pytest={env.automation_capabilities.get('pytest')}, playwright={env.automation_capabilities.get('playwright')}",
        ]
        return "; ".join(reasons)
