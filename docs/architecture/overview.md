# QA Agent Platform - Architecture Overview

## System Context

The QA Agent Platform is an autonomous AI-powered QA automation platform that monitors Slack, investigates application issues, identifies affected services, reproduces defects, executes regression tests, generates missing automated tests, and reports findings to engineering teams.

## High-Level Architecture

```mermaid
graph TB
    subgraph "External Systems"
        Slack[Slack]
        Jira[Jira]
        GitHub[GitHub]
        Confluence[Confluence]
        GCPLogging[GCP Logging]
    end

    subgraph "QA Agent Platform"
        SlackWorker[Slack Monitoring Worker]
        Intake[Issue Intake & Normalization]
        Dedup[Deduplication & Prioritization]
        Queue[Pending Issues Queue]
        
        subgraph "Temporal Workflow Orchestration"
            ParentWF[Parent Workflow]
            ChildWF1[Child Workflow: Service A]
            ChildWF2[Child Workflow: Service B]
            ChildWF3[Child Workflow: Service N]
        end
        
        subgraph "LangGraph Multi-Agent System"
            TriageAgent[Triage Agent]
            InvestigationAgent[Investigation Agent]
            DependencyAgent[Dependency Discovery Agent]
            EnvironmentAgent[Environment Agent]
            ReproductionAgent[Reproduction Agent]
            TestAnalysisAgent[Test Analysis Agent]
            TestGenerationAgent[Test Generation Agent]
            TestValidationAgent[Test Validation Agent]
            ReportingAgent[Reporting Agent]
        end
        
        Registry[Application & Service Registry]
        EnvMgmt[Environment Management]
        TestExec[Test Execution Framework]
        Knowledge[Knowledge Management]
        Reporting[Reporting Service]
    end

    subgraph "Data Stores"
        PostgreSQL[(Cloud SQL PostgreSQL)]
        Pinecone[(Pinecone Vector DB)]
        GCS[(Google Cloud Storage)]
        PubSub[Google Pub/Sub]
        SecretManager[Secret Manager]
    end

    Slack --> SlackWorker
    SlackWorker --> Intake
    Intake --> Dedup
    Dedup --> Queue
    Queue --> PubSub
    PubSub --> ParentWF
    
    ParentWF --> ChildWF1
    ParentWF --> ChildWF2
    ParentWF --> ChildWF3
    
    ParentWF --> TriageAgent
    ParentWF --> InvestigationAgent
    ParentWF --> DependencyAgent
    ParentWF --> EnvironmentAgent
    ParentWF --> ReproductionAgent
    ParentWF --> TestAnalysisAgent
    ParentWF --> TestGenerationAgent
    ParentWF --> TestValidationAgent
    ParentWF --> ReportingAgent
    
    TriageAgent --> Registry
    InvestigationAgent --> Registry
    InvestigationAgent --> Knowledge
    DependencyAgent --> Registry
    EnvironmentAgent --> EnvMgmt
    ReproductionAgent --> TestExec
    TestAnalysisAgent --> TestExec
    TestAnalysisAgent --> Knowledge
    TestGenerationAgent --> TestExec
    TestGenerationAgent --> GitHub
    TestValidationAgent --> TestExec
    ReportingAgent --> Slack
    ReportingAgent --> Jira
    
    Registry --> PostgreSQL
    Knowledge --> Pinecone
    Knowledge --> GCS
    Knowledge --> PostgreSQL
    TestExec --> GCS
    ParentWF --> PubSub
    ChildWF1 --> PubSub
    ChildWF2 --> PubSub
    ChildWF3 --> PubSub
```

## Component Responsibilities

### 1. Slack Monitoring Worker
- Monitors configured Slack channels and threads
- Identifies potential application defects
- Extracts issue descriptions, timestamps, error messages, endpoints, environments
- Publishes normalized issues to Pub/Sub

### 2. Issue Intake and Normalization
- Receives raw Slack messages from Pub/Sub
- Normalizes into structured issue format
- Classifies issue category (defect, performance, integration, etc.)
- Persists to PostgreSQL

### 3. Issue Deduplication and Prioritization
- Deduplicates related reports
- Assigns priority and severity
- Routes low-confidence detections for human review
- Moves accepted issues to Pending Issues Queue

### 4. Pending Issues Queue
- Pub/Sub topic for accepted issues
- Triggers Temporal workflow per issue

### 5. Temporal Workflow Orchestrator
- Manages durable, retryable workflows per issue
- Coordinates parent/child workflows for dependency investigation
- Handles timeouts, retries, approvals, and recovery
- Each issue gets independent workflow with unique ID

### 6. LangGraph Multi-Agent System
Coordinates agent reasoning within workflows:
- **Triage Agent**: Classifies issues, identifies applications, determines severity
- **Investigation Agent**: Gathers evidence from Slack, Jira, Confluence, GitHub, GCP Logging
- **Dependency Discovery Agent**: Identifies affected services via registry dependency graph
- **Environment Agent**: Selects/prepares QA/integration environments
- **Reproduction Agent**: Creates and executes reproduction scenarios
- **Test Analysis Agent**: Discovers existing tests, identifies coverage gaps
- **Test Generation Agent**: Creates missing regression tests
- **Test Validation Agent**: Executes generated tests, verifies defect detection
- **Reporting Agent**: Aggregates results, updates Slack and Jira

### 7. Application and Service Registry (PostgreSQL)
Authoritative source for:
- Application information (ID, name, owners, repos, tech stack, environments)
- Service information (endpoints, runtime, dependencies, ownership)
- Dependency graph (app→API, service→DB, service→service, etc.)

### 8. Environment Management
- Maintains environment profiles (versions, config, credentials, health checks)
- Selects closest compatible environment
- Validates configuration compatibility

### 9. Test Execution Framework
- Pytest for backend/API testing
- Requests for REST API interactions
- Playwright for UI testing
- Captures results and evidence

### 10. Knowledge Management
- **PostgreSQL**: Authoritative storage (defects, root-cause, ownership, dependencies, execution results)
- **Pinecone**: Semantic retrieval (historical defects, docs, procedures, guides)
- **GCS**: Artifacts (test results, screenshots, logs)

### 11. Reporting Service
- Aggregates workflow results
- Updates Slack threads and Jira tickets
- Provides execution traceability

## Data Flow

### Issue Detection Flow
```
Slack Message → Slack Worker → Pub/Sub → Intake → Normalize → Deduplicate → Queue → Pub/Sub
```

### Workflow Execution Flow
```
Pub/Sub Message → Temporal Workflow Start → Triage Agent → Investigation Agent → 
Dependency Agent → (Child Workflows for each affected service) → 
Environment Agent → Reproduction Agent → Test Analysis Agent → 
Test Generation Agent → Test Validation Agent → Reporting Agent → Slack/Jira
```

## Communication Patterns

### Synchronous (Request/Response)
- API calls between services
- Database queries
- LLM invocations

### Asynchronous (Event-Driven)
- Slack messages → Pub/Sub → Workers
- Workflow signals and updates
- Cross-workflow coordination

### Temporal-Specific
- Workflow execution (durable, retryable)
- Activity execution (short-lived, retryable)
- Child workflows (independent, aggregated by parent)
- Signals (external input to running workflow)
- Queries (read-only access to workflow state)

## Data Contracts

### Issue Schema
```json
{
  "issue_id": "uuid",
  "source": "slack",
  "source_ref": "channel_id/thread_ts",
  "title": "string",
  "description": "string",
  "category": "enum[defect|performance|integration|...]",
  "severity": "enum[critical|high|medium|low]",
  "priority": "enum[P0|P1|P2|P3]",
  "status": "enum[DETECTED|QUEUED|INVESTIGATING|...]",
  "application_ids": ["uuid"],
  "service_ids": ["uuid"],
  "environment": "string",
  "error_message": "string?",
  "endpoints": ["string"],
  "reproduction_info": "string?",
  "created_at": "timestamp",
  "updated_at": "timestamp",
  "lifecycle_history": [
    {"state": "string", "timestamp": "timestamp", "actor": "string"}
  ],
  "workflow_id": "string?",
  "correlation_id": "string"
}
```

### Application Schema
```json
{
  "application_id": "uuid",
  "name": "string",
  "description": "string",
  "business_owner": "string",
  "technical_owner": "string",
  "slack_channels": ["string"],
  "github_repos": ["string"],
  "confluence_spaces": ["string"],
  "tech_stack": ["string"],
  "environments": ["string"],
  "test_suites": ["string"],
  "created_at": "timestamp",
  "updated_at": "timestamp"
}
```

### Service Schema
```json
{
  "service_id": "uuid",
  "name": "string",
  "application_id": "uuid",
  "api_endpoints": ["string"],
  "repository": "string",
  "runtime": "string",
  "database_dependencies": ["string"],
  "cache_dependencies": ["string"],
  "messaging_dependencies": ["string"],
  "external_integrations": ["string"],
  "ownership": "string",
  "created_at": "timestamp",
  "updated_at": "timestamp"
}
```

### Dependency Schema
```json
{
  "dependency_id": "uuid",
  "source_type": "enum[application|service]",
  "source_id": "uuid",
  "target_type": "enum[service|database|cache|messaging|external_api]",
  "target_id": "uuid",
  "relationship": "string",
  "criticality": "enum[critical|high|medium|low]",
  "version": "string?",
  "environments": ["string"],
  "verified_at": "timestamp?",
  "created_at": "timestamp",
  "updated_at": "timestamp"
}
```

## Retry, Timeout, and Idempotency Policies

### Temporal Workflow
- **Workflow Execution Timeout**: 24 hours
- **Workflow Run Timeout**: 4 hours
- **Activity Timeout**: 30 minutes (configurable per activity)
- **Activity Retry Policy**: Exponential backoff, max 3 attempts
- **Child Workflow Timeout**: 2 hours

### Pub/Sub
- **Ack Deadline**: 10 minutes
- **Message Retention**: 7 days
- **Dead Letter Topic**: For messages exceeding max delivery attempts

### Database
- **Connection Pool**: 10-20 connections
- **Query Timeout**: 30 seconds
- **Transaction Retry**: 3 attempts with exponential backoff

### Idempotency
- All workflow activities must be idempotent
- Use correlation IDs for deduplication
- Database operations use upsert patterns
- External API calls include idempotency keys

## Correlation IDs

Every issue and workflow carries:
- `issue_id`: Unique identifier for the issue
- `workflow_id`: Temporal workflow ID
- `correlation_id`: Shared across parent/child workflows
- `parent_workflow_id`: For child workflows
- `trace_id`: OpenTelemetry trace ID for observability

## Authoritative Data Ownership

| Data | Authoritative Store | Indexed In |
|------|---------------------|------------|
| Applications, Services, Dependencies | PostgreSQL | - |
| Historical Defects | Jira / PostgreSQL | Pinecone |
| Root-Cause Reports | Jira / Document Repo | Pinecone |
| Architecture Docs | Confluence / Git | Pinecone |
| Ownership | PostgreSQL | - |
| Environment Config | Git / Config Mgmt | - |
| Reproduction Procedures | Git / PostgreSQL | Pinecone |
| Test Code | GitHub | - |
| Flaky Test Stats | PostgreSQL | - |
| Execution Results | PostgreSQL / GCS | - |