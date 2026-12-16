"""Investigation Agent - Gathers evidence from external systems."""


from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import InvestigationFindings


class InvestigationAgent(BaseAgent):
    """Agent responsible for investigating issues across external systems."""

    def __init__(self):
        super().__init__("investigation", max_retries=3)

    def get_required_tools(self) -> list[str]:
        return [
            "slack_fetch_thread",
            "jira_search",
            "confluence_search",
            "github_search",
            "gcp_logging_query",
            "deployment_history",
        ]

    async def execute(self, state: AgentState) -> AgentState:
        """Gather evidence from all available sources."""
        state.update_agent(self.name)

        if not state.issue_data:
            state.add_error(self.name, "No issue data provided")
            return state

        issue = state.issue_data
        triage = state.investigation_findings.get("triage", {}) if state.investigation_findings else {}
        scope = triage.get("investigation_scope", ["logs", "deployment_history"])

        findings = InvestigationFindings(
            slack_analysis={},
            jira_tickets=[],
            confluence_docs=[],
            github_changes=[],
            gcp_logs={},
            deployment_history=[],
        )

        # Fetch Slack thread context
        if "slack" in scope or "logs" in scope:
            findings.slack_analysis = await self._fetch_slack_context(issue)

        # Search Jira for related tickets
        if "jira" in scope or "deployment_history" in scope:
            findings.jira_tickets = await self._search_jira(issue)

        # Search Confluence for documentation
        if "docs" in scope or "architecture" in scope:
            findings.confluence_docs = await self._search_confluence(issue)

        # Search GitHub for recent changes
        if "recent_changes" in scope or "deployment_history" in scope:
            findings.github_changes = await self._search_github(issue)

        # Query GCP Logging
        if "logs" in scope or "metrics" in scope:
            findings.gcp_logs = await self._query_gcp_logs(issue)

        # Get deployment history
        if "deployment_history" in scope:
            findings.deployment_history = await self._get_deployment_history(issue)

        # Identify root cause hypothesis
        findings.root_cause_hypothesis = self._hypothesize_root_cause(findings)

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["investigation"] = findings.model_dump()

        return state

    async def _fetch_slack_context(self, issue) -> dict:
        """Fetch Slack thread context and related messages."""
        # Placeholder - would use Slack SDK to fetch thread
        return {
            "messages_analyzed": 0,
            "key_info": [],
            "participants": [],
            "thread_url": f"https://slack.com/archives/{issue.source_ref}" if issue.source_ref else None,
        }

    async def _search_jira(self, issue) -> list[dict]:
        """Search Jira for related tickets."""
        # Placeholder - would use Jira API
        return []

    async def _search_confluence(self, issue) -> list[dict]:
        """Search Confluence for relevant documentation."""
        # Placeholder - would use Confluence API
        return []

    async def _search_github(self, issue) -> list[dict]:
        """Search GitHub for recent commits/PRs related to the issue."""
        # Placeholder - would use GitHub API
        return []

    async def _query_gcp_logs(self, issue) -> dict:
        """Query GCP Logging for relevant error logs."""
        # Placeholder - would use Cloud Logging API
        return {
            "errors_found": 0,
            "relevant_entries": [],
            "time_range": "last_24h",
        }

    async def _get_deployment_history(self, issue) -> list[dict]:
        """Get recent deployment history for affected services."""
        # Placeholder - would query deployment system
        return []

    def _hypothesize_root_cause(self, findings: InvestigationFindings) -> str:
        """Generate root cause hypothesis based on findings."""
        hypotheses = []

        if findings.gcp_logs.get("errors_found", 0) > 0:
            hypotheses.append("Application errors detected in logs")

        if findings.github_changes:
            hypotheses.append("Recent code changes may have introduced regression")

        if findings.deployment_history:
            hypotheses.append("Recent deployment may be related")

        if not hypotheses:
            return "Insufficient evidence to form hypothesis"

        return "; ".join(hypotheses)
