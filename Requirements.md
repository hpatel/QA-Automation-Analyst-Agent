# QA Agent Platform – System Specifications

**Version:** 1.1  
**Status:** Approved baseline – implementation pending

## 1. Project Objective

Build an autonomous AI-powered QA automation platform that monitors Slack, investigates application issues, identifies affected services, reproduces defects, executes regression tests, generates missing automated tests, and reports findings to engineering teams.

The platform will support web applications, backend APIs, distributed services, databases, messaging systems, and external dependencies.

## 2. Approved Technology Stack

| Component | Technology |
|---|---|
| Language | Python |
| API framework | FastAPI |
| Workflow orchestration | Temporal |
| Agent orchestration | LangGraph |
| LLM | Gemini, task-specific models |
| Structured database | Cloud SQL PostgreSQL |
| Vector database | Pinecone |
| Message queue | Google Pub/Sub |
| Cloud | GCP |
| Compute | GKE |
| Artifacts | Google Cloud Storage |
| Secrets | Google Secret Manager |
| UI automation | Playwright |
| API automation | Pytest + Requests |
| Source control | GitHub |
| Issue tracking | Jira |
| Documentation | Confluence |
| Logging | Google Cloud Logging |
| Distributed tracing | OpenTelemetry |
| Agent observability | Langfuse or LangSmith |

Temporal deployment must be selected based on the lowest total startup cost, including infrastructure and operational overhead. The system must remain portable between Temporal Cloud and self-hosted deployments.

## 3. Initial Application Scope

The first implementation will support two applications:

1. A web application with browser-based workflows and backend APIs.
2. A distributed backend API/service with database and messaging dependencies.

Additional applications must be onboarded through configuration and registry entries rather than requiring changes to the core QA workflow.

## 4. Core Architecture

The system consists of:

1. Slack Monitoring Worker
2. Issue Intake and Normalization
3. Issue Deduplication and Prioritization
4. Pending Issues Queue
5. Temporal Workflow Orchestrator
6. LangGraph Multi-Agent System
7. Application and Service Registry
8. Environment Management
9. Test Execution Framework
10. QA Knowledge Management
11. Reporting Service
12. Observability and Audit Infrastructure

Each accepted issue creates an independent Temporal workflow.

LangGraph coordinates agent reasoning and conditional execution within the workflow.

Temporal manages durability, retries, timeouts, child workflows, approvals, and recovery.

## 5. Slack Monitoring and Issue Intake

Monitor configured Slack channels and their relevant threads.

The monitoring worker must:

- Identify potential application defects.
- Process new messages and relevant replies.
- Support a configurable historical lookback window, initially three days.
- Map channels to applications.
- Extract issue descriptions, timestamps, error messages, endpoints, environments, and reproduction information.
- Deduplicate messages and related reports.
- Persist normalized issues.
- Publish accepted issues to Pub/Sub.

Issue classification categories:

- Application defect
- API/service defect
- Performance issue
- Integration issue
- Data integrity issue
- Configuration issue
- Environment issue
- Operational incident
- Feature request
- General discussion

Low-confidence detections should be routed for review.

## 6. Issue Lifecycle

Supported states:

DETECTED → QUEUED → INVESTIGATING → ENVIRONMENT_READY → REPRODUCING → TESTING → GENERATING_TESTS → COMPLETED

Additional states:

- DUPLICATE
- NOT_REPRODUCIBLE
- NEEDS_HUMAN_REVIEW
- BLOCKED
- FAILED

Each issue must have a unique ID, lifecycle history, priority, severity, application references, and workflow references.

## 7. Application and Service Registry

PostgreSQL is the authoritative application registry.

Maintain:

### Application information
- Application ID and name
- Description
- Business and technical owners
- Slack channels
- GitHub repositories
- Confluence documentation
- Technology stack
- Environments
- Test suites

### Service information
- Service ID and name
- Parent application
- API endpoints
- Repository
- Runtime technology
- Database dependencies
- Cache dependencies
- Messaging dependencies
- External integrations
- Service ownership

### Dependency information

Maintain a directed dependency graph supporting:

- Application → API
- Application → Service
- Service → Database
- Service → Redis
- Service → Pub/Sub
- Service → External API
- Service → Other service

Relationships must support versioning, environment applicability, criticality, and verification timestamps.

## 8. Multi-Agent Responsibilities

### Triage Agent
Classifies issues, identifies applications, determines severity and priority, and recommends investigation scope.

### Investigation Agent
Investigates Slack discussions, Jira tickets, Confluence, GitHub, Google Cloud Logging, deployment information, and historical defects.

### Dependency Discovery Agent
Identifies directly and indirectly affected services and recommends further investigation.

### Environment Agent
Selects existing QA/integration environments, validates configuration compatibility, and prepares test data.

### Reproduction Agent
Creates reproduction scenarios and executes API/UI reproduction tests.

### Test Analysis Agent
Discovers existing tests, determines relevance, and identifies coverage gaps.

### Test Generation Agent
Creates missing regression tests following existing repository conventions.

### Test Validation Agent
Executes generated tests and verifies that they meaningfully detect the reported defect.

### Reporting Agent
Aggregates results and updates Slack and Jira.

Agents should be logical responsibilities, not necessarily separate permanently running services.

## 9. Dependency Investigation

Use the registry to discover affected systems.

The parent workflow should decide whether a dependency requires additional investigation.

Independent applications and services can be delegated to Temporal child workflows.

Each child workflow must share:

- Parent issue ID
- Correlation ID
- Service ID
- Investigation scope

The parent aggregates all findings.

Shared databases and other shared dependencies require coordination to prevent conflicting tests.

## 10. Environment Management

Use existing QA/integration environments initially.

Maintain environment profiles describing:

- Application/service versions
- Configuration references
- Database dependencies
- Messaging dependencies
- Credentials references
- Test fixtures
- Health checks
- Available automation capabilities

The Environment Agent must select the closest compatible environment and explain its selection.

Temporary environments can be introduced in later releases.

Production data and uncontrolled production modifications are prohibited.

## 11. Test Execution

Initial supported frameworks:

- Pytest for backend/API testing.
- Requests for REST API interactions.
- Playwright for UI testing.

Support:

- API tests
- Integration tests
- UI/end-to-end tests
- Database validation
- Event-driven workflow validation
- Contract testing in a subsequent release

Test selection should consider affected applications, services, endpoints, dependencies, historical defects, and test coverage metadata.

All executions must capture results and supporting evidence.

## 12. Test Generation

Generated tests must:

1. Identify a genuine coverage gap.
2. Follow existing repository conventions.
3. Reuse existing fixtures and utilities.
4. Include meaningful assertions.
5. Pass static checks.
6. Execute successfully against the appropriate environment.
7. Detect the reported defect where feasible.
8. Be evaluated for flakiness.
9. Be submitted as GitHub pull requests.

The agent may create PRs automatically but cannot merge them without human approval.

## 13. Knowledge Management

### Authoritative storage

| Information | Storage |
|---|---|
| Historical defects | Jira/PostgreSQL |
| Root-cause reports | Jira/document repository |
| Architecture documentation | Confluence/Git |
| Ownership | PostgreSQL |
| Dependencies | PostgreSQL |
| Environment configuration | Git/configuration management |
| Reproduction procedures | Git/PostgreSQL |
| Test code | GitHub |
| Flaky test statistics | PostgreSQL |
| Execution results | PostgreSQL/GCS |

### Pinecone

Use Pinecone for semantic retrieval of:

- Historical defects
- Root-cause reports
- Architecture documentation
- Service documentation
- Reproduction procedures
- Troubleshooting guides

Pinecone is an index, not the authoritative source of application data.

### Knowledge lifecycle

Every record should support versioning, validity periods, source references, status, and last verification timestamp.

Architecture and configuration changes should trigger invalidation or revalidation of affected knowledge.

Historical defects should remain searchable.

Initial retention policies:

- Historical defects: retain subject to company policy.
- Detailed test artifacts: 90 days.
- Test summaries: retain longer.
- Architecture/configuration versions: archive.
- Stale knowledge validation: weekly, supplemented by event-driven invalidation.

## 14. Integrations

Initial integrations:

| System | Capabilities |
|---|---|
| Slack | Monitoring, threads, notifications |
| Jira | Historical issues, issue creation, updates |
| GitHub | Repository inspection, test discovery, PR creation |
| Confluence | Architecture and documentation retrieval |
| Google Cloud Logging | Application logs and error investigation |

GitHub, Jira, and Confluence must use least-privilege access.

## 15. Observability

Use OpenTelemetry and an agent tracing platform.

Record:

- Issue ID
- Workflow ID
- Parent/child workflow IDs
- Agent executions
- Tool calls
- Tool results
- Decision summaries
- LLM model/version
- Token consumption
- Execution duration
- Errors and retries
- Test evidence

Sensitive values must be redacted.

## 16. Security and Autonomy

The system may automatically:

- Investigate issues.
- Retrieve logs and documentation.
- Execute approved tests.
- Generate test code.
- Create GitHub branches and PRs.
- Report findings.

Human approval is required for:

- PR merging.
- Destructive environment operations.
- Unapproved database modifications.
- Production changes.
- Sensitive configuration changes.

All agent tools must have explicit permission boundaries.

## 17. Initial Release Acceptance Criteria

The first production-capable release must:

1. Detect Slack-reported issues.
2. Normalize and deduplicate issues.
3. Start durable Temporal workflows.
4. Identify applications and services.
5. Retrieve relevant investigation evidence.
6. Select existing QA/integration environments.
7. Reproduce API defects using Pytest.
8. Discover and execute existing tests.
9. Report results to Slack.
10. Provide full execution traceability.
11. Recover from worker failures.
12. Enforce human approval boundaries.

Automated test generation, PR creation, and broader UI automation are subsequent release milestones.