"""Dependency Discovery Agent - Identifies affected services via dependency graph."""

from uuid import UUID

from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import ServiceInfo


class DependencyDiscoveryAgent(BaseAgent):
    """Agent responsible for discovering affected services through dependency analysis."""

    def __init__(self):
        super().__init__("dependency_discovery", max_retries=2)

    def get_required_tools(self) -> list[str]:
        return ["registry_query", "dependency_graph_traversal"]

    async def execute(self, state: AgentState) -> AgentState:
        """Discover affected services using the dependency graph."""
        state.update_agent(self.name)

        if not state.issue_data:
            state.add_error(self.name, "No issue data provided")
            return state

        issue = state.issue_data
        directly_affected = issue.service_ids or []

        # Traverse dependency graph to find indirectly affected services
        affected_services = []

        for service_id in directly_affected:
            # Get service info
            service_info = await self._get_service_info(service_id)
            if service_info:
                affected_services.append(service_info)

            # Find downstream dependencies
            downstream = await self._get_downstream_dependencies(service_id)
            for dep in downstream:
                dep_info = await self._get_service_info(dep["target_id"])
                if dep_info:
                    dep_info.impact_reason = f"downstream_of_{service_id}"
                    affected_services.append(dep_info)

            # Find shared dependencies (databases, caches, messaging)
            shared = await self._get_shared_dependencies(service_id)
            for dep in shared:
                dep_info = await self._get_service_info(dep["target_id"])
                if dep_info:
                    dep_info.impact_reason = f"shared_dependency_with_{service_id}"
                    affected_services.append(dep_info)

        # Deduplicate
        seen = set()
        unique_services = []
        for svc in affected_services:
            if svc.service_id not in seen:
                seen.add(svc.service_id)
                unique_services.append(svc)

        state.affected_services = unique_services

        # Prepare child workflow inputs
        child_inputs = []
        for svc in unique_services:
            if svc.service_id not in directly_affected:
                child_inputs.append({
                    "parent_issue_id": str(state.issue_id),
                    "correlation_id": str(state.correlation_id),
                    "service_id": str(svc.service_id),
                    "investigation_scope": "targeted",
                    "parent_findings": state.investigation_findings or {},
                    "impact_reason": getattr(svc, "impact_reason", "dependency"),
                })

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["dependency_discovery"] = {
            "directly_affected": [str(s) for s in directly_affected],
            "total_affected": len(unique_services),
            "child_workflows_needed": len(child_inputs),
            "services": [
                {
                    "service_id": str(svc.service_id),
                    "name": svc.name,
                    "impact_reason": getattr(svc, "impact_reason", "direct"),
                }
                for svc in unique_services
            ],
        }

        return state

    async def _get_service_info(self, service_id: UUID) -> ServiceInfo | None:
        """Get service information from registry."""
        # Placeholder - would query registry database
        return ServiceInfo(
            service_id=service_id,
            name=f"service-{service_id}",
            application_id=UUID("00000000-0000-0000-0000-000000000000"),
            endpoints=[],
        )

    async def _get_downstream_dependencies(self, service_id: UUID) -> list[dict]:
        """Get downstream service dependencies."""
        # Placeholder - would query dependency graph
        return []

    async def _get_shared_dependencies(self, service_id: UUID) -> list[dict]:
        """Get shared dependencies (databases, caches, messaging)."""
        # Placeholder - would query dependency graph for shared resources
        return []
