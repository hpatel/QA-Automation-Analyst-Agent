"""LangGraph agent state definitions."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from qa_agent.shared.schemas import (
    EnvironmentProfile,
    GeneratedTestResponse,
    InvestigationFindings,
    IssueData,
    ReproductionResult,
    ServiceInfo,
    TestInfo,
    ValidationResult,
)


@dataclass
class AgentState:
    """Global state passed between agents in the LangGraph workflow."""

    # Issue identification
    issue_id: UUID
    correlation_id: UUID
    workflow_id: str

    # Current execution context
    current_agent: str = ""
    human_approval_needed: bool = False
    human_approval_response: dict | None = None

    # Issue data
    issue_data: IssueData | None = None

    # Investigation phase
    investigation_findings: InvestigationFindings | None = None
    affected_services: list[ServiceInfo] = field(default_factory=list)

    # Environment phase
    environment: EnvironmentProfile | None = None

    # Reproduction phase
    reproduction_result: ReproductionResult | None = None

    # Test analysis phase
    existing_tests: list[TestInfo] = field(default_factory=list)
    coverage_gaps: list[dict] = field(default_factory=list)

    # Test generation phase
    generated_tests: list[GeneratedTestResponse] = field(default_factory=list)

    # Test validation phase
    validation_results: list[ValidationResult] = field(default_factory=list)

    # Reporting phase
    report: dict | None = None

    # Errors and retries
    errors: list[dict] = field(default_factory=list)
    retry_count: dict[str, int] = field(default_factory=dict)

    # Observability
    agent_events: list[dict] = field(default_factory=list)
    token_usage: dict[str, int] = field(default_factory=dict)
    total_duration_ms: int = 0

    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def update_agent(self, agent_name: str) -> None:
        """Update current agent and timestamp."""
        self.current_agent = agent_name
        self.updated_at = datetime.utcnow()

    def add_error(self, agent: str, error: str, recoverable: bool = True) -> None:
        """Add an error to the state."""
        self.errors.append({
            "agent": agent,
            "error": error,
            "recoverable": recoverable,
            "timestamp": datetime.utcnow().isoformat(),
        })

    def increment_retry(self, agent: str) -> int:
        """Increment retry count for an agent."""
        count = self.retry_count.get(agent, 0) + 1
        self.retry_count[agent] = count
        return count

    def can_retry(self, agent: str, max_retries: int = 3) -> bool:
        """Check if agent can retry."""
        return self.retry_count.get(agent, 0) < max_retries

    def record_agent_event(
        self,
        agent: str,
        event_type: str,
        model: str | None = None,
        model_version: str | None = None,
        prompt_version: str | None = None,
        tool_calls: list[dict] | None = None,
        decision: str | None = None,
        duration_ms: int = 0,
        tokens_input: int = 0,
        tokens_output: int = 0,
        tokens_total: int = 0,
        metadata: dict | None = None,
    ) -> None:
        """Record an agent event for observability."""
        event = {
            "agent": agent,
            "event_type": event_type,
            "timestamp": datetime.utcnow().isoformat(),
            "workflow_id": self.workflow_id,
            "issue_id": str(self.issue_id),
            "correlation_id": str(self.correlation_id),
        }
        if model:
            event["model"] = model
        if model_version:
            event["model_version"] = model_version
        if prompt_version:
            event["prompt_version"] = prompt_version
        if tool_calls:
            event["tool_calls"] = tool_calls
        if decision:
            event["decision"] = decision
        if duration_ms:
            event["duration_ms"] = duration_ms
            self.total_duration_ms += duration_ms
        if tokens_input:
            event["tokens_input"] = tokens_input
            self.token_usage["input"] = self.token_usage.get("input", 0) + tokens_input
        if tokens_output:
            event["tokens_output"] = tokens_output
            self.token_usage["output"] = self.token_usage.get("output", 0) + tokens_output
        if tokens_total:
            event["tokens_total"] = tokens_total
            self.token_usage["total"] = self.token_usage.get("total", 0) + tokens_total
        if metadata:
            event["metadata"] = metadata
        self.agent_events.append(event)

    def get_observability_summary(self) -> dict:
        """Get observability summary for the workflow."""
        return {
            "workflow_id": self.workflow_id,
            "issue_id": str(self.issue_id),
            "correlation_id": str(self.correlation_id),
            "total_events": len(self.agent_events),
            "total_duration_ms": self.total_duration_ms,
            "token_usage": self.token_usage,
            "agents_executed": list({e["agent"] for e in self.agent_events}),
            "errors": len(self.errors),
            "retries": sum(self.retry_count.values()),
        }
