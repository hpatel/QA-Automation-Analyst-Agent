"""Test Validation Agent - Executes generated tests and verifies they detect defects."""


from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState
from qa_agent.shared.schemas import GeneratedTestResponse, ValidationResult


class TestValidationAgent(BaseAgent):
    """Agent responsible for validating generated tests."""

    def __init__(self):
        super().__init__("test_validation", max_retries=2)

    def get_required_tools(self) -> list[str]:
        return ["test_runner", "flaky_detector", "github_pr_updater"]

    async def execute(self, state: AgentState) -> AgentState:
        """Execute generated tests and verify they detect the defect."""
        state.update_agent(self.name)

        if not state.generated_tests:
            state.add_error(self.name, "No generated tests to validate")
            return state

        validation_results = []
        all_passed = True

        for test in state.generated_tests:
            result = await self._validate_test(test, state)
            validation_results.append(result)

            if not result.passed:
                all_passed = False

            # Update test with validation result
            test.validation_status = "PASSED" if result.passed else "FAILED"
            test.detects_defect = result.detects_defect

        state.validation_results = validation_results

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["test_validation"] = {
            "total_validated": len(validation_results),
            "passed": sum(1 for r in validation_results if r.passed),
            "failed": sum(1 for r in validation_results if not r.passed),
            "detect_defect": sum(1 for r in validation_results if r.detects_defect),
            "all_passed": all_passed,
        }

        return state

    async def _validate_test(self, test: GeneratedTestResponse, state: AgentState) -> ValidationResult:
        """Validate a single generated test."""
        # Placeholder - would execute test in environment
        # For now, simulate validation

        # Run test multiple times to check for flakiness
        flaky = await self._check_flakiness(test)

        # Check if test detects the defect
        detects = await self._check_defect_detection(test, state)

        passed = not flaky and detects

        return ValidationResult(
            test_id=test.test_id,
            passed=passed,
            detects_defect=detects,
            flaky=flaky,
            execution_time_ms=100,  # Placeholder
            error_message=None if passed else "Test failed or flaky",
        )

    async def _check_flakiness(self, test: GeneratedTestResponse) -> bool:
        """Run test multiple times to detect flakiness."""
        # Placeholder - would run test 3-5 times
        return False

    async def _check_defect_detection(self, test: GeneratedTestResponse, state: AgentState) -> bool:
        """Verify test detects the reported defect."""
        # Placeholder - would run test against reproduction scenario
        return test.detects_defect
