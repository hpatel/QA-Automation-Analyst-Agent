"""Temporal workflow definitions for QA Agent."""

import asyncio
from datetime import timedelta
from uuid import UUID

from temporalio import workflow
from temporalio.common import RetryPolicy

# Import activities
with workflow.unsafe.imports_passed_through():
    from qa_agent.workflows.activities import (
        DependencyDiscoveryResult,
        EnvironmentSelectionResult,
        InvestigationResult,
        ReportingResult,
        ReproductionResult,
        TestAnalysisResult,
        TestGenerationResult,
        TestValidationResult,
        TriageResult,
        analyze_existing_tests,
        discover_dependencies,
        generate_missing_tests,
        investigate_issue,
        report_results,
        reproduce_defect,
        select_environment,
        triage_issue,
        validate_generated_tests,
    )


@workflow.defn
class IssueInvestigationWorkflow:
    """Parent workflow for investigating an issue end-to-end."""

    @workflow.run
    async def run(
        self,
        issue_id: UUID,
        correlation_id: UUID,
        priority: str = "P1",
        timeout_hours: int = 24,
    ) -> dict:
        """
        Execute the full issue investigation workflow.

        Args:
            issue_id: Unique identifier for the issue
            correlation_id: Correlation ID for tracing
            priority: Issue priority (P0-P3)
            timeout_hours: Maximum workflow execution time

        Returns:
            Dictionary with investigation results
        """
        workflow.logger.info(
            "Starting issue investigation workflow",
            issue_id=str(issue_id),
            correlation_id=str(correlation_id),
        )

        # Configure activity options
        activity_options = {
            "start_to_close_timeout": timedelta(minutes=30),
            "retry_policy": RetryPolicy(
                initial_interval=timedelta(seconds=10),
                maximum_interval=timedelta(minutes=5),
                maximum_attempts=3,
            ),
        }

        # Step 1: Triage
        triage_result: TriageResult = await workflow.execute_activity(
            triage_issue,
            issue_id,
            **activity_options,
        )
        workflow.logger.info("Triage completed", issue_id=str(issue_id))

        # Step 2: Investigate
        investigation_result: InvestigationResult = await workflow.execute_activity(
            investigate_issue,
            issue_id,
            triage_result,
            **activity_options,
        )
        workflow.logger.info("Investigation completed", issue_id=str(issue_id))

        # Step 3: Discover dependencies
        dependency_result: DependencyDiscoveryResult = await workflow.execute_activity(
            discover_dependencies,
            issue_id,
            investigation_result,
            **activity_options,
        )
        workflow.logger.info(
            "Dependency discovery completed",
            issue_id=str(issue_id),
            child_workflows=len(dependency_result.child_workflow_inputs),
        )

        # Step 4: Spawn child workflows for each affected service
        child_results = []
        if dependency_result.child_workflow_inputs:
            child_futures = []
            for child_input in dependency_result.child_workflow_inputs:
                child_future = workflow.start_child_workflow(
                    ServiceInvestigationWorkflow.run,
                    child_input,
                    id=f"service-investigation-{child_input['service_id']}-{correlation_id}",
                    task_queue="qa-agent-tasks",
                )
                child_futures.append(child_future)

            # Wait for all child workflows to complete
            child_results = await asyncio.gather(*child_futures, return_exceptions=True)

            # Handle any failures
            for i, result in enumerate(child_results):
                if isinstance(result, Exception):
                    workflow.logger.error(
                        "Child workflow failed",
                        service_id=dependency_result.child_workflow_inputs[i]["service_id"],
                        error=str(result),
                    )

        # Step 5: Select environment
        environment_result: EnvironmentSelectionResult = await workflow.execute_activity(
            select_environment,
            issue_id,
            **activity_options,
        )
        workflow.logger.info(
            "Environment selected",
            issue_id=str(issue_id),
            environment=environment_result.environment_name,
        )

        # Step 6: Reproduce defect
        reproduction_result: ReproductionResult = await workflow.execute_activity(
            reproduce_defect,
            issue_id,
            environment_result,
            **activity_options,
        )
        workflow.logger.info(
            "Reproduction completed",
            issue_id=str(issue_id),
            reproduced=reproduction_result.reproduced,
        )

        # Step 7: Analyze existing tests
        analysis_result: TestAnalysisResult = await workflow.execute_activity(
            analyze_existing_tests,
            issue_id,
            reproduction_result,
            **activity_options,
        )
        workflow.logger.info(
            "Test analysis completed",
            issue_id=str(issue_id),
            gaps=len(analysis_result.coverage_gaps),
        )

        # Step 8: Generate missing tests (if enabled)
        generation_result: TestGenerationResult = await workflow.execute_activity(
            generate_missing_tests,
            issue_id,
            analysis_result,
            **activity_options,
        )
        workflow.logger.info(
            "Test generation completed",
            issue_id=str(issue_id),
            generated=len(generation_result.generated_tests),
        )

        # Step 9: Validate generated tests
        validation_result: TestValidationResult = await workflow.execute_activity(
            validate_generated_tests,
            issue_id,
            generation_result,
            **activity_options,
        )
        workflow.logger.info(
            "Test validation completed",
            issue_id=str(issue_id),
            all_passed=validation_result.all_passed,
        )

        # Step 10: Report results
        reporting_result: ReportingResult = await workflow.execute_activity(
            report_results,
            issue_id,
            validation_result,
            **activity_options,
        )
        workflow.logger.info("Reporting completed", issue_id=str(issue_id))

        # Compile final result
        return {
            "issue_id": str(issue_id),
            "correlation_id": str(correlation_id),
            "status": "COMPLETED" if validation_result.all_passed else "FAILED",
            "triage": {
                "applications": [str(a) for a in triage_result.application_ids],
                "services": [str(s) for s in triage_result.service_ids],
            },
            "investigation": investigation_result.findings,
            "dependencies": {
                "affected_services": len(dependency_result.affected_services),
                "child_workflows": len(dependency_result.child_workflow_inputs),
                "child_results": [
                    r if not isinstance(r, Exception) else {"error": str(r)}
                    for r in child_results
                ],
            },
            "environment": environment_result.environment_name,
            "reproduction": {
                "reproduced": reproduction_result.reproduced,
                "evidence": reproduction_result.evidence,
            },
            "test_analysis": {
                "existing_tests": len(analysis_result.existing_tests),
                "coverage_gaps": len(analysis_result.coverage_gaps),
            },
            "test_generation": {
                "generated": len(generation_result.generated_tests),
                "pr_urls": generation_result.pr_urls,
            },
            "test_validation": {
                "all_passed": validation_result.all_passed,
                "results": validation_result.validation_results,
            },
            "reporting": {
                "report_url": reporting_result.report_url,
                "slack_updated": reporting_result.slack_updated,
                "jira_updated": reporting_result.jira_updated,
            },
        }


@workflow.defn
class ServiceInvestigationWorkflow:
    """Child workflow for investigating a specific service."""

    @workflow.run
    async def run(self, input_data: dict) -> dict:
        """
        Execute service-specific investigation.

        Args:
            input_data: Dictionary with parent_issue_id, correlation_id, service_id,
                       investigation_scope, parent_findings

        Returns:
            Dictionary with service investigation results
        """
        parent_issue_id = UUID(input_data["parent_issue_id"])
        UUID(input_data["correlation_id"])
        service_id = UUID(input_data["service_id"])
        investigation_scope = input_data.get("investigation_scope", "full")
        input_data.get("parent_findings", {})

        workflow.logger.info(
            "Starting service investigation",
            parent_issue_id=str(parent_issue_id),
            service_id=str(service_id),
            scope=investigation_scope,
        )

        # For child workflows, we run a subset of activities focused on the service
        # In a real implementation, these would be service-specific activities

        # Simulate service-specific investigation
        findings = {
            "service_id": str(service_id),
            "scope": investigation_scope,
            "parent_findings_summary": "Inherited from parent",
            "service_specific_findings": [],
        }

        reproduction_result = {
            "service_id": str(service_id),
            "reproduced": False,
            "evidence": {},
        }

        test_results = {
            "service_id": str(service_id),
            "tests_run": 0,
            "passed": 0,
            "failed": 0,
        }

        generated_tests = []

        workflow.logger.info(
            "Service investigation completed",
            service_id=str(service_id),
        )

        return {
            "service_id": str(service_id),
            "findings": findings,
            "reproduction_result": reproduction_result,
            "test_results": test_results,
            "generated_tests": generated_tests,
        }
