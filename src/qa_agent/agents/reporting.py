"""Reporting Agent - Aggregates results and reports to Slack/Jira."""

from uuid import UUID

from qa_agent.agents.base import BaseAgent
from qa_agent.agents.state import AgentState


class ReportingAgent(BaseAgent):
    """Agent responsible for aggregating results and reporting."""

    def __init__(self):
        super().__init__("reporting", max_retries=3)

    def get_required_tools(self) -> list[str]:
        return ["slack_poster", "jira_updater", "gcs_uploader", "report_generator"]

    async def execute(self, state: AgentState) -> AgentState:
        """Aggregate all findings and report to stakeholders."""
        state.update_agent(self.name)

        if not state.issue_data:
            state.add_error(self.name, "No issue data provided")
            return state

        issue = state.issue_data

        # Generate comprehensive report
        report = self._generate_report(state)
        state.report = report

        # Upload report to GCS
        report_url = await self._upload_report(report, issue.issue_id)

        # Post to Slack
        slack_posted = await self._post_to_slack(issue, report, report_url)

        # Update Jira
        jira_updated = await self._update_jira(issue, report, report_url)

        state.investigation_findings = state.investigation_findings or {}
        state.investigation_findings["reporting"] = {
            "report_url": report_url,
            "slack_posted": slack_posted,
            "jira_updated": jira_updated,
            "summary": report.get("executive_summary", ""),
        }

        return state

    def _generate_report(self, state: AgentState) -> dict:
        """Generate comprehensive investigation report."""
        issue = state.issue_data
        triage = state.investigation_findings.get("triage", {})
        investigation = state.investigation_findings.get("investigation", {})
        deps = state.investigation_findings.get("dependency_discovery", {})
        env = state.investigation_findings.get("environment", {})
        repro = state.investigation_findings.get("reproduction", {})
        test_analysis = state.investigation_findings.get("test_analysis", {})
        test_gen = state.investigation_findings.get("test_generation", {})
        test_val = state.investigation_findings.get("test_validation", {})

        return {
            "issue_id": str(issue.issue_id),
            "title": issue.title,
            "category": issue.category.value if issue.category else "unknown",
            "severity": issue.severity.value if issue.severity else "unknown",
            "executive_summary": self._generate_executive_summary(
                triage, investigation, repro, test_val
            ),
            "triage": triage,
            "investigation": investigation,
            "dependencies": deps,
            "environment": env,
            "reproduction": repro,
            "test_analysis": test_analysis,
            "test_generation": test_gen,
            "test_validation": test_val,
            "generated_tests": [
                {
                    "file_path": t.file_path,
                    "test_type": t.test_type.value,
                    "detects_defect": t.detects_defect,
                    "validation_status": t.validation_status,
                }
                for t in state.generated_tests
            ],
            "validation_results": [
                {
                    "test_id": str(v.test_id),
                    "passed": v.passed,
                    "detects_defect": v.detects_defect,
                    "flaky": v.flaky,
                }
                for v in state.validation_results
            ],
        }

    def _generate_executive_summary(
        self, triage: dict, investigation: dict, repro: dict, test_val: dict
    ) -> str:
        """Generate executive summary."""
        parts = []

        category = triage.get("category", "unknown")
        severity = triage.get("severity", "unknown")
        parts.append(f"Issue classified as {category} with {severity} severity.")

        reproduced = repro.get("reproduced", False)
        if reproduced:
            parts.append("Defect successfully reproduced in test environment.")
        else:
            parts.append("Defect could not be reproduced; may be environment-specific or intermittent.")

        root_cause = investigation.get("root_cause_hypothesis")
        if root_cause:
            parts.append(f"Root cause hypothesis: {root_cause}")

        tests_passed = test_val.get("all_passed", False)
        if tests_passed:
            parts.append("All generated regression tests pass and detect the defect.")
        else:
            parts.append("Some generated tests need review.")

        return " ".join(parts)

    async def _upload_report(self, report: dict, issue_id: UUID) -> str:
        """Upload report to GCS."""
        # Placeholder - would upload to Cloud Storage
        return f"gs://qa-agent-reports/{issue_id}/report.json"

    async def _post_to_slack(self, issue, report: dict, report_url: str) -> bool:
        """Post summary to Slack thread."""
        # Placeholder - would use Slack SDK
        return False

    async def _update_jira(self, issue, report: dict, report_url: str) -> bool:
        """Update Jira ticket with findings."""
        # Placeholder - would use Jira API
        return False
