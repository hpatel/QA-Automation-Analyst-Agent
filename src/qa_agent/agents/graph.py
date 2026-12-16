"""LangGraph workflow orchestration for QA agents."""

from typing import Any
from uuid import UUID

from langgraph.graph import END, StateGraph

from qa_agent.agents.dependency_discovery import DependencyDiscoveryAgent
from qa_agent.agents.environment import EnvironmentAgent
from qa_agent.agents.investigation import InvestigationAgent
from qa_agent.agents.reporting import ReportingAgent
from qa_agent.agents.reproduction import ReproductionAgent
from qa_agent.agents.reproduction_classification import ReproductionClassificationAgent
from qa_agent.agents.reproduction_planning import ReproductionPlanningAgent
from qa_agent.agents.state import AgentState
from qa_agent.agents.test_analysis import TestAnalysisAgent
from qa_agent.agents.test_generation import TestGenerationAgent
from qa_agent.agents.test_validation import TestValidationAgent
from qa_agent.agents.triage import TriageAgent

# Initialize agents
triage_agent = TriageAgent()
investigation_agent = InvestigationAgent()
dependency_agent = DependencyDiscoveryAgent()
environment_agent = EnvironmentAgent()
reproduction_planning_agent = ReproductionPlanningAgent()
reproduction_agent = ReproductionAgent()
reproduction_classification_agent = ReproductionClassificationAgent()
test_analysis_agent = TestAnalysisAgent()
test_generation_agent = TestGenerationAgent()
test_validation_agent = TestValidationAgent()
reporting_agent = ReportingAgent()


async def triage_node(state: AgentState) -> AgentState:
    """Triage node."""
    return await triage_agent.run_with_retry(state)


async def investigation_node(state: AgentState) -> AgentState:
    """Investigation node."""
    return await investigation_agent.run_with_retry(state)


async def dependency_node(state: AgentState) -> AgentState:
    """Dependency discovery node."""
    return await dependency_agent.run_with_retry(state)


async def environment_node(state: AgentState) -> AgentState:
    """Environment selection node."""
    return await environment_agent.run_with_retry(state)


async def reproduction_planning_node(state: AgentState) -> AgentState:
    """Reproduction planning node."""
    return await reproduction_planning_agent.run_with_retry(state)


async def reproduction_node(state: AgentState) -> AgentState:
    """Reproduction node."""
    return await reproduction_agent.run_with_retry(state)


async def reproduction_classification_node(state: AgentState) -> AgentState:
    """Reproduction classification node."""
    return await reproduction_classification_agent.run_with_retry(state)


async def test_analysis_node(state: AgentState) -> AgentState:
    """Test analysis node."""
    return await test_analysis_agent.run_with_retry(state)


async def test_generation_node(state: AgentState) -> AgentState:
    """Test generation node."""
    return await test_generation_agent.run_with_retry(state)


async def test_validation_node(state: AgentState) -> AgentState:
    """Test validation node."""
    return await test_validation_agent.run_with_retry(state)


async def reporting_node(state: AgentState) -> AgentState:
    """Reporting node."""
    return await reporting_agent.run_with_retry(state)


def should_continue_investigation(state: AgentState) -> str:
    """Determine if investigation should continue or needs human approval."""
    if state.human_approval_needed:
        return "human_approval"
    return "continue"


def should_generate_tests(state: AgentState) -> str:
    """Determine if test generation should run."""
    gaps = state.coverage_gaps or []
    if gaps:
        return "generate"
    return "skip_generation"


def should_validate_tests(state: AgentState) -> str:
    """Determine if test validation should run."""
    tests = state.generated_tests or []
    if tests:
        return "validate"
    return "skip_validation"


def should_classify_reproduction(state: AgentState) -> str:
    """Determine if reproduction classification should run."""
    if state.reproduction_result:
        return "classify"
    return "skip_classification"


# Build the graph
workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("triage", triage_node)
workflow.add_node("investigation", investigation_node)
workflow.add_node("dependency_discovery", dependency_node)
workflow.add_node("environment", environment_node)
workflow.add_node("reproduction_planning", reproduction_planning_node)
workflow.add_node("reproduction", reproduction_node)
workflow.add_node("reproduction_classification", reproduction_classification_node)
workflow.add_node("test_analysis", test_analysis_node)
workflow.add_node("test_generation", test_generation_node)
workflow.add_node("test_validation", test_validation_node)
workflow.add_node("reporting", reporting_node)

# Add edges
workflow.set_entry_point("triage")
workflow.add_edge("triage", "investigation")
workflow.add_edge("investigation", "dependency_discovery")
workflow.add_edge("dependency_discovery", "environment")
workflow.add_edge("environment", "reproduction_planning")
workflow.add_edge("reproduction_planning", "reproduction")
workflow.add_edge("reproduction", "reproduction_classification")
workflow.add_edge("reproduction_classification", "test_analysis")

# Conditional edges
workflow.add_conditional_edges(
    "test_analysis",
    should_generate_tests,
    {
        "generate": "test_generation",
        "skip_generation": "test_validation",
    },
)

workflow.add_conditional_edges(
    "test_generation",
    should_validate_tests,
    {
        "validate": "test_validation",
        "skip_validation": "reporting",
    },
)

workflow.add_conditional_edges(
    "reproduction_classification",
    should_classify_reproduction,
    {
        "classify": "test_analysis",
        "skip_classification": "test_analysis",
    },
)

workflow.add_edge("test_validation", "reporting")
workflow.add_edge("reporting", END)

# Compile
app = workflow.compile()


async def run_agent_workflow(
    issue_id: UUID,
    correlation_id: UUID,
    workflow_id: str,
    issue_data: Any,
) -> AgentState:
    """Run the complete agent workflow for an issue."""
    initial_state = AgentState(
        issue_id=issue_id,
        correlation_id=correlation_id,
        workflow_id=workflow_id,
        issue_data=issue_data,
    )

    result = await app.ainvoke(initial_state)
    return result
