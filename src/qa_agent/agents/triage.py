"""Triage Agent - Classifies issues, identifies applications, determines severity."""

from uuid import UUID

from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import (
    IssueCategory,
    IssueData,
    IssuePriority,
    IssueSeverity,
)


class TriageAgent(BaseAgent):
    """Agent responsible for initial issue triage and classification."""

    def __init__(self):
        super().__init__("triage", max_retries=2)

    def get_required_tools(self) -> list[str]:
        return ["registry_lookup", "llm_classify"]

    async def execute(self, state: AgentState) -> AgentState:
        """Classify issue and identify affected applications/services."""
        state.update_agent(self.name)

        if not state.issue_data:
            state.add_error(self.name, "No issue data provided")
            return state

        issue = state.issue_data

        # If already classified (from intake), use those values
        if issue.category and issue.severity and issue.priority:
            state.investigation_findings = state.investigation_findings or {}
            state.investigation_findings["triage"] = {
                "category": issue.category.value,
                "severity": issue.severity.value,
                "priority": issue.priority.value,
                "source": "intake",
            }
        else:
            # Use LLM to classify (placeholder - would call actual LLM)
            classification = await self._classify_with_llm(issue)
            issue.category = classification["category"]
            issue.severity = classification["severity"]
            issue.priority = classification["priority"]

            state.investigation_findings = state.investigation_findings or {}
            state.investigation_findings["triage"] = {
                **classification,
                "source": "llm",
            }

        # Identify applications and services from registry
        apps, services = await self._identify_applications_services(issue)
        issue.application_ids = apps
        issue.service_ids = services

        state.investigation_findings["triage"]["applications"] = [str(a) for a in apps]
        state.investigation_findings["triage"]["services"] = [str(s) for s in services]

        # Determine investigation scope
        scope = self._determine_scope(issue, services)
        state.investigation_findings["triage"]["investigation_scope"] = scope

        return state

    async def _classify_with_llm(self, issue: IssueData) -> dict:
        """Classify issue using LLM (placeholder)."""
        # In production, this would call Gemini with a structured prompt
        text = f"{issue.title} {issue.description or ''} {issue.error_message or ''}".lower()

        # Simple keyword-based classification (placeholder)
        category = IssueCategory.APPLICATION_DEFECT
        if any(kw in text for kw in ["api", "endpoint", "rest", "graphql", "500", "502", "503"]):
            category = IssueCategory.API_SERVICE_DEFECT
        elif any(kw in text for kw in ["slow", "latency", "timeout", "performance"]):
            category = IssueCategory.PERFORMANCE_ISSUE
        elif any(kw in text for kw in ["integration", "webhook", "third-party", "external"]):
            category = IssueCategory.INTEGRATION_ISSUE
        elif any(kw in text for kw in ["data", "corrupt", "inconsistent", "missing"]):
            category = IssueCategory.DATA_INTEGRITY_ISSUE

        severity = IssueSeverity.MEDIUM
        if any(kw in text for kw in ["critical", "outage", "down", "all users", "production"]):
            severity = IssueSeverity.CRITICAL
        elif any(kw in text for kw in ["high", "major", "blocking", "urgent"]):
            severity = IssueSeverity.HIGH
        elif any(kw in text for kw in ["low", "minor", "cosmetic", "typos"]):
            severity = IssueSeverity.LOW

        priority = IssuePriority.P2
        if severity == IssueSeverity.CRITICAL:
            priority = IssuePriority.P0
        elif severity == IssueSeverity.HIGH:
            priority = IssuePriority.P1
        elif severity == IssueSeverity.LOW:
            priority = IssuePriority.P3

        return {
            "category": category,
            "severity": severity,
            "priority": priority,
        }

    async def _identify_applications_services(
        self, issue: IssueData
    ) -> tuple[list[UUID], list[UUID]]:
        """Identify affected applications and services from registry."""
        # In production, this would query the registry database
        # For now, return what's already in the issue or empty lists
        apps = issue.application_ids or []
        services = issue.service_ids or []

        # If empty, could use LLM to infer from endpoints, error messages, etc.
        if not apps and not services and issue.endpoints:
            # Placeholder: would query registry for endpoints
            pass

        return apps, services

    def _determine_scope(
        self, issue: IssueData, services: list[UUID]
    ) -> list[str]:
        """Determine investigation scope based on issue and services."""
        scope = ["logs", "deployment_history", "recent_changes"]

        if issue.category == IssueCategory.PERFORMANCE_ISSUE:
            scope.extend(["metrics", "traces", "profiling"])
        elif issue.category == IssueCategory.DATA_INTEGRITY_ISSUE:
            scope.extend(["database_logs", "audit_trails"])
        elif issue.category == IssueCategory.INTEGRATION_ISSUE:
            scope.extend(["external_api_logs", "webhook_deliveries"])

        if services:
            scope.append("service_dependencies")

        return scope
