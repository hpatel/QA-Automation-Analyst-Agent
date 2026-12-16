"""Reproduction Classification Agent - Classifies reproduction results and determines next actions."""

from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import (
    ReproductionClassification,
    ReproductionClassificationResult,
    ReproductionResult,
    TestType,
)


class ReproductionClassificationAgent(BaseAgent):
    """Agent responsible for classifying reproduction results and determining next actions."""

    def __init__(self):
        super().__init__("reproduction_classification", max_retries=2)

    def get_required_tools(self) -> list[str]:
        return ["evidence_analyzer", "decision_engine"]

    async def execute(self, state: AgentState) -> AgentState:
        """Classify reproduction result and determine next action."""
        state.update_agent(self.name)

        if not state.reproduction_result:
            state.add_error(self.name, "No reproduction result to classify")
            return state

        result = state.reproduction_result
        classification = self._classify_reproduction(result)

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["reproduction_classification"] = {
            "classification": classification.classification.value,
            "confidence": classification.confidence,
            "evidence_summary": classification.evidence_summary,
            "recommended_action": classification.recommended_action,
            "requires_human_review": classification.requires_human_review,
            "review_reason": classification.review_reason,
        }

        # Set human approval needed if required
        if classification.requires_human_review:
            state.human_approval_needed = True
            state.human_approval_response = None

        return state

    def _classify_reproduction(self, result: ReproductionResult) -> "ReproductionClassificationResult":
        """Classify reproduction result based on evidence."""
        from qa_agent.shared.schemas import ReproductionClassificationResult

        if not result.reproduced:
            # Check if we have enough evidence to conclude not reproducible
            if result.evidence and len(result.evidence) > 0:
                return ReproductionClassificationResult(
                    classification=ReproductionClassification.NOT_REPRODUCIBLE,
                    confidence=0.7,
                    evidence_summary=f"Reproduction attempted via {result.test_type.value} but issue not reproduced. Evidence collected: {list(result.evidence.keys())}",
                    recommended_action="Investigate environment differences or intermittent nature",
                    requires_human_review=True,
                    review_reason="Issue not reproduced - may be environment-specific or intermittent",
                )
            else:
                return ReproductionClassificationResult(
                    classification=ReproductionClassification.UNABLE_TO_VALIDATE,
                    confidence=0.5,
                    evidence_summary="Reproduction attempted but no evidence collected",
                    recommended_action="Review reproduction setup and environment configuration",
                    requires_human_review=True,
                    review_reason="Unable to validate - no evidence collected",
                )

        # Issue was reproduced
        # Check for intermittent indicators
        if result.test_type == TestType.UI:
            # UI tests can be flaky
            return ReproductionClassificationResult(
                classification=ReproductionClassification.REPRODUCIBLE,
                confidence=0.9,
                evidence_summary=f"Issue reproduced via {result.test_type.value}. Steps: {len(result.reproduction_steps)} steps executed. Evidence: {list(result.evidence.keys())}",
                recommended_action="Proceed to test analysis and regression test generation",
                requires_human_review=False,
            )

        # API reproduction is generally more reliable
        return ReproductionClassificationResult(
            classification=ReproductionClassification.REPRODUCIBLE,
            confidence=0.95,
            evidence_summary=f"Issue reproduced via {result.test_type.value}. Steps: {len(result.reproduction_steps)} steps executed. Evidence: {list(result.evidence.keys())}",
            recommended_action="Proceed to test analysis and regression test generation",
            requires_human_review=False,
        )
