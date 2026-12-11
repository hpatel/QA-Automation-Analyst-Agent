# Phase 1 — Core Cloud Infrastructure

**Objective:** Implement the infrastructure required to run the QA agent platform in GCP.

## Item 1.1 — Configure GCP project and infrastructure

**Summary:** Establish the cloud infrastructure for development and production.

**Implementation details:**
- GKE for long-running workers and test execution.
- Cloud SQL PostgreSQL.
- Pub/Sub.
- GCS for screenshots, logs, reports, and test artifacts.
- Secret Manager for credentials.
- Configure service accounts, IAM, networking, and environment separation.
- Use infrastructure-as-code where practical.

**Acceptance criteria:**
- Required GCP services are provisioned.
- Service accounts have appropriate permissions.
- Development and production configurations are separated.

## Item 1.2 — Implement PostgreSQL database

**Summary:** Establish PostgreSQL as the authoritative store for application metadata, issues, workflows, and execution history.

**Implementation details:**
- Configure SQLAlchemy and database migrations.
- Create initial schemas for issues, applications, services, workflows, and executions.
- Add indexes for common queries.
- Configure connection pooling and transaction management.
- Use Cloud SQL as the hosted database.

**Acceptance criteria:**
- Database migrations execute successfully.
- Application can connect to Cloud SQL.
- CRUD operations and transactions are tested.

## Item 1.3 — Implement Temporal workflows

**Summary:** Establish durable workflow execution for long-running QA investigations.

**Implementation details:**
- Evaluate Temporal Cloud versus self-hosting on GKE.
- Select the lower-cost practical option, considering maintenance and operational overhead.
- Implement a basic parent workflow and sample activity.
- Configure task queues, retries, timeouts, and workflow identifiers.
- Ensure activities are idempotent where required.

**Acceptance criteria:**
- Workflows execute in the cloud.
- Failed activities retry according to policy.
- Worker restarts do not lose workflow progress.
- Workflow execution can be inspected.

## Item 1.4 — Implement Google Pub/Sub integration

**Summary:** Provide asynchronous messaging between Slack intake and QA processing.

**Implementation details:**
- Create issue-processing topic and subscription.
- Implement publisher and subscriber modules.
- Define normalized issue message schema.
- Configure retry and dead-letter handling.
- Include issue ID and correlation ID.

**Acceptance criteria:**
- Messages can be published and consumed by cloud workers.
- Duplicate delivery does not create duplicate workflows.
- Failed messages can be inspected and reprocessed.

## Item 1.5 — Implement cloud deployment pipeline

**Summary:** Deploy Python services and workers from GitHub without requiring local infrastructure.

**Implementation details:**
- Configure GitHub Actions.
- Build container images.
- Push images to Artifact Registry.
- Deploy to GKE.
- Configure environment variables and Secret Manager access.
- Support separate development and production deployments.

**Acceptance criteria:**
- A code change can be deployed through the pipeline.
- Deployment failures are visible.
- Secrets are not embedded in images or source code.

## Item 1.6 — Implement observability foundation

**Summary:** Establish consistent logging and tracing across cloud components.

**Implementation details:**
- Add structured application logs.
- Add OpenTelemetry instrumentation.
- Propagate issue ID, workflow ID, parent workflow ID, and correlation ID.
- Capture workflow failures, activity duration, and retries.
- Integrate with Google Cloud Logging.

**Acceptance criteria:**
- Logs can be correlated across services.
- Workflow failures and execution duration are observable.
- Sensitive information is redacted.

**Phase completion:** Core infrastructure is deployed and operational in GCP.