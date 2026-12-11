# Phase 4 — Multi-Agent Investigation

**Objective:** Implement cloud-hosted agents that investigate queued issues, identify affected services, gather evidence, and determine next QA actions.

## Item 4.1 — Implement shared investigation state

**Summary:** Define the structured state passed between LangGraph agents.

**Implementation details:**
- Include issue details, application, affected services, severity, hypotheses, evidence, dependencies, confidence, and investigation status.
- Preserve source references.
- Track agent decisions and tool results.
- Define state update and validation rules.

**Acceptance criteria:**
- Agents share a consistent typed state.
- State changes are traceable.
- Invalid state updates are rejected.

## Item 4.2 — Implement triage agent

**Summary:** Determine issue category, severity, priority, and investigation scope.

**Implementation details:**
- Analyze normalized issue information.
- Retrieve application and service metadata.
- Assign severity and processing priority separately.
- Identify missing details.
- Route low-confidence issues to human review.

**Acceptance criteria:**
- Triage produces structured output.
- Severity and priority are distinct.
- Low-confidence decisions are escalated.

## Item 4.3 — Implement investigation agent

**Summary:** Gather evidence and develop testable defect hypotheses.

**Implementation details:**
- Search Slack threads.
- Retrieve Jira issues and historical defects.
- Search Confluence and GitHub.
- Retrieve relevant Google Cloud Logging information.
- Examine deployments, errors, and traces where available.
- Produce evidence-backed hypotheses with source references.

**Acceptance criteria:**
- Investigation results include supporting evidence.
- Sources and timestamps are retained.
- Unsupported assumptions are clearly identified.

## Item 4.4 — Implement dependency impact analysis

**Summary:** Identify services and dependencies that may be affected.

**Implementation details:**
- Query the application/service registry.
- Traverse direct and relevant transitive dependencies.
- Identify critical dependencies.
- Determine which dependencies require independent investigation.
- Avoid creating unnecessary child workflows.

**Acceptance criteria:**
- Affected dependency candidates are identified.
- Each candidate includes its relationship to the original service.
- Investigation scope is recorded.

## Item 4.5 — Implement parent and child Temporal workflows

**Summary:** Support independent investigation of related services while retaining a single parent issue workflow.

**Implementation details:**
- Parent workflow coordinates the overall issue.
- Launch child QA workflows for dependencies requiring independent investigation.
- Pass parent issue ID, correlation ID, and service ID.
- Aggregate child findings.
- Implement timeouts, retries, cancellation, and failure handling.
- Avoid duplicate child workflows for the same issue and service.

**Acceptance criteria:**
- Parent workflows can launch and monitor child workflows.
- Child results are returned to the parent.
- Failures in one child do not silently discard other results.

## Item 4.6 — Implement investigation reporting

**Summary:** Produce consolidated investigation results for downstream reproduction workflows.

**Implementation details:**
- Aggregate agent findings and child workflow results.
- Record affected components and confidence.
- Identify reproduction requirements.
- Classify unresolved questions and blockers.
- Route uncertain or high-risk decisions for human review.

**Acceptance criteria:**
- Investigation produces structured results.
- Findings are linked to evidence.
- Workflow can proceed, request review, or stop with a clear reason.

## Item 4.7 — Implement agent observability

**Summary:** Capture agent behavior for debugging, traceability, and cost control.

**Implementation details:**
- Record agent name, model, model version, prompt version, tool calls, decisions, timestamps, retries, token usage, and duration.
- Redact sensitive information.
- Propagate workflow and issue identifiers.
- Connect traces through OpenTelemetry and an agent observability platform.

**Acceptance criteria:**
- An investigation can be reconstructed from recorded events.
- Agent failures and expensive operations can be identified.
- Sensitive credentials are not logged.

**Phase completion:** Cloud-hosted agents can investigate issues, analyze dependencies, coordinate child workflows, and produce evidence-backed findings.