# Phase 5 — Environment Selection and Reproduction

**Objective:** Select existing QA environments, validate readiness, and reproduce reported defects using cloud-hosted test execution workers.

## Item 5.1 — Implement environment registry

**Summary:** Track available QA and integration environments.

**Implementation details:**
- Store environment name, application, services, URLs, versions, configuration, database references, and availability.
- Track environment capabilities and limitations.
- Associate environments with relevant test suites.
- Initially support existing QA/integration environments only.

**Acceptance criteria:**
- Environments can be registered and queried.
- Applications and services can be mapped to environments.
- Environment availability and configuration are visible.

## Item 5.2 — Implement environment selection agent

**Summary:** Select the closest suitable environment for reproducing an issue.

**Implementation details:**
- Compare application and service versions.
- Check configuration and schema compatibility.
- Consider database and messaging dependencies.
- Consider issue-specific environment requirements.
- Explain why an environment was selected or rejected.

**Acceptance criteria:**
- Selection considers relevant compatibility factors.
- Incompatible environments are rejected.
- Selection decisions are recorded.

## Item 5.3 — Implement environment readiness validation

**Summary:** Verify that the selected environment is usable before executing reproduction steps.

**Implementation details:**
- Check service health and endpoint availability.
- Validate required dependencies.
- Verify database and messaging connectivity where applicable.
- Check test credentials and permissions.
- Detect environment configuration mismatches.
- Escalate unavailable or unsafe environments.

**Acceptance criteria:**
- Environment readiness is validated before execution.
- Failures are reported with actionable reasons.
- The system does not proceed against an unsuitable environment.

## Item 5.4 — Implement shared environment concurrency control

**Summary:** Allow regression and reproduction tests to run concurrently without interfering with each other.

**Implementation details:**
- Configure per-application concurrency limits.
- Implement resource locks for shared databases, test accounts, queues, and other mutable resources.
- Use PostgreSQL-backed locking or an equivalent reliable coordination mechanism.
- Implement lock acquisition timeouts, leases, and cleanup.
- Support concurrent read-only tests where safe.
- Serialize tests that modify shared state.
- Prevent conflicting test data operations.

**Acceptance criteria:**
- Concurrent executions respect application limits.
- Conflicting resource operations are serialized.
- Locks are released after completion or failure.
- Stale locks can be recovered safely.

## Item 5.5 — Implement reproduction planning agent

**Summary:** Convert investigation findings into executable reproduction steps.

**Implementation details:**
- Generate structured reproduction steps.
- Identify required API requests, UI interactions, data, and expected outcomes.
- Reuse known reproduction procedures where available.
- Identify prerequisites and cleanup requirements.
- Validate that steps do not contain prohibited operations.

**Acceptance criteria:**
- Reproduction plans are structured and actionable.
- Steps reference supporting evidence.
- Unsafe or destructive steps are blocked or require human approval.

## Item 5.6 — Implement cloud reproduction execution engine

**Summary:** Execute approved reproduction steps using cloud-hosted test workers.

**Implementation details:**
- Use Requests and pytest for API reproduction.
- Use Playwright for browser-based reproduction.
- Run test workers in GKE.
- Capture request/response details, screenshots, logs, and timestamps.
- Integrate with environment concurrency and resource locking.
- Store artifacts in GCS.
- Apply execution timeouts and retry policies.

**Acceptance criteria:**
- API and UI reproduction steps execute in GKE.
- Evidence is captured and associated with the issue.
- Execution respects environment limits and locks.
- Failures and timeouts are reported.

## Item 5.7 — Implement reproduction result classification

**Summary:** Determine whether the issue was reproduced and decide the next workflow action.

**Implementation details:**
- Classify results as:
  - Reproducible
  - Not reproducible
  - Intermittent
  - Unable to validate
  - Blocked
- Compare actual and expected behavior.
- Retain execution evidence.
- Do not interpret failure to reproduce as proof that the issue is invalid.
- Route ambiguous results to human review.

**Acceptance criteria:**
- Every execution produces a structured outcome.
- Findings include supporting evidence.
- Parent workflow receives the result and recommended next action.

**Phase completion:** The platform can select and validate existing QA environments, coordinate concurrent cloud test execution, and reproduce issues through API and browser automation.