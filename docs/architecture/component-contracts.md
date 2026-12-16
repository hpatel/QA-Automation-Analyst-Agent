# QA Agent Platform - Component Contracts

## API Contracts

### FastAPI REST Endpoints

#### Health Check
```
GET /health
Response: 200 OK
{
  "status": "healthy",
  "version": "0.1.0",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

#### Issue Management
```
POST /api/v1/issues
Request:
{
  "source": "slack",
  "source_ref": "C123456/1705312200.123456",
  "title": "API returning 500 on /users endpoint",
  "description": "Users reporting 500 errors when fetching user list",
  "category": "api_defect",
  "severity": "high",
  "environment": "staging",
  "error_message": "Internal Server Error",
  "endpoints": ["/api/v1/users"],
  "reproduction_info": "Call GET /api/v1/users with valid token"
}

Response: 201 Created
{
  "issue_id": "uuid",
  "status": "QUEUED",
  "workflow_id": "temporal-workflow-id",
  "created_at": "timestamp"
}
```

```
GET /api/v1/issues/{issue_id}
Response: 200 OK
{
  "issue_id": "uuid",
  "title": "string",
  "status": "INVESTIGATING",
  "progress": {
    "current_step": "REPRODUCING",
    "completed_steps": ["TRIAGE", "INVESTIGATION", "DEPENDENCY_DISCOVERY"],
    "findings": {...}
  },
  "updated_at": "timestamp"
}
```

```
GET /api/v1/issues
Query Params: status, application_id, severity, limit, offset
Response: 200 OK
{
  "issues": [...],
  "total": 100,
  "limit": 20,
  "offset": 0
}
```

#### Application Registry
```
POST /api/v1/applications
Request:
{
  "name": "User Service",
  "description": "Manages user accounts and profiles",
  "business_owner": "product-team",
  "technical_owner": "backend-team",
  "slack_channels": ["C123456"],
  "github_repos": ["org/user-service"],
  "confluence_spaces": ["US"],
  "tech_stack": ["Python", "FastAPI", "PostgreSQL"],
  "environments": ["dev", "staging", "prod"],
  "test_suites": ["unit", "integration", "e2e"]
}

Response: 201 Created
{
  "application_id": "uuid",
  "created_at": "timestamp"
}
```

```
GET /api/v1/applications/{application_id}
Response: 200 OK
{
  "application_id": "uuid",
  "name": "string",
  "services": [...],
  "dependencies": [...]
}
```

#### Service Registry
```
POST /api/v1/services
Request:
{
  "name": "User API",
  "application_id": "uuid",
  "api_endpoints": ["/api/v1/users", "/api/v1/users/{id}"],
  "repository": "org/user-service",
  "runtime": "Python 3.11",
  "database_dependencies": ["users_db"],
  "cache_dependencies": ["redis-cache"],
  "messaging_dependencies": ["user-events"],
  "external_integrations": ["auth-provider"],
  "ownership": "backend-team"
}

Response: 201 Created
{
  "service_id": "uuid",
  "created_at": "timestamp"
}
```

#### Dependency Management
```
POST /api/v1/dependencies
Request:
{
  "source_type": "service",
  "source_id": "uuid",
  "target_type": "database",
  "target_id": "uuid",
  "relationship": "reads/writes user data",
  "criticality": "critical",
  "version": "1.0",
  "environments": ["staging", "prod"]
}

Response: 201 Created
{
  "dependency_id": "uuid",
  "created_at": "timestamp"
}
```

```
GET /api/v1/dependencies/graph?source_id={uuid}&direction=downstream
Response: 200 OK
{
  "nodes": [...],
  "edges": [...]
}
```

#### Workflow Management
```
GET /api/v1/workflows/{workflow_id}
Response: 200 OK
{
  "workflow_id": "string",
  "issue_id": "uuid",
  "status": "RUNNING",
  "current_activity": "reproduction",
  "child_workflows": [...],
  "started_at": "timestamp",
  "execution_time_seconds": 120
}
```

```
POST /api/v1/workflows/{workflow_id}/signal
Request:
{
  "signal_name": "human_approval",
  "payload": {"approved": true, "comment": "Approved for test generation"}
}
Response: 200 OK
{
  "signaled": true
}
```

#### Test Execution
```
POST /api/v1/test-executions
Request:
{
  "issue_id": "uuid",
  "test_type": "api",
  "target_service": "uuid",
  "environment": "staging",
  "test_selection": "affected_endpoints"
}

Response: 201 Created
{
  "execution_id": "uuid",
  "status": "RUNNING"
}
```

```
GET /api/v1/test-executions/{execution_id}
Response: 200 OK
{
  "execution_id": "uuid",
  "status": "COMPLETED",
  "results": {
    "total": 50,
    "passed": 48,
    "failed": 2,
    "skipped": 0
  },
  "evidence": {
    "logs_url": "gs://bucket/logs/...",
    "screenshots_url": "gs://bucket/screenshots/...",
    "report_url": "gs://bucket/reports/..."
  },
  "completed_at": "timestamp"
}
```

## Temporal Workflow Contracts

### Parent Workflow: Issue Investigation

```python
@workflow.defn
class IssueInvestigationWorkflow:
    @workflow.run
    async def run(self, input: IssueInvestigationInput) -> IssueInvestigationOutput:
        """
        Input:
        {
            "issue_id": "uuid",
            "correlation_id": "uuid",
            "priority": "P1",
            "timeout_hours": 24
        }
        
        Output:
        {
            "issue_id": "uuid",
            "status": "COMPLETED|FAILED|NEEDS_HUMAN_REVIEW",
            "findings": {...},
            "test_results": {...},
            "generated_tests": [...],
            "report_url": "string"
        }
        """
```

**Activities:**
1. `triage_issue` - Classify and scope the issue
2. `investigate_issue` - Gather evidence from external systems
3. `discover_dependencies` - Identify affected services
4. `spawn_child_workflows` - For each affected service
5. `select_environment` - Choose QA/integration environment
6. `reproduce_defect` - Execute reproduction tests
7. `analyze_existing_tests` - Discover and run relevant tests
8. `generate_missing_tests` - Create regression tests for gaps
9. `validate_generated_tests` - Verify tests detect the defect
10. `compile_report` - Aggregate findings
11. `report_results` - Update Slack and Jira

**Signals:**
- `human_approval` - Pause for human review
- `cancel_investigation` - Terminate workflow

**Queries:**
- `get_progress` - Current step and findings
- `get_evidence` - Collected investigation evidence

### Child Workflow: Service Investigation

```python
@workflow.defn
class ServiceInvestigationWorkflow:
    @workflow.run
    async def run(self, input: ServiceInvestigationInput) -> ServiceInvestigationOutput:
        """
        Input:
        {
            "parent_issue_id": "uuid",
            "correlation_id": "uuid",
            "service_id": "uuid",
            "investigation_scope": "full|targeted",
            "parent_findings": {...}
        }
        
        Output:
        {
            "service_id": "uuid",
            "findings": {...},
            "reproduction_result": {...},
            "test_results": {...},
            "generated_tests": [...]
        }
        """
```

**Activities:** Same as parent but scoped to single service.

## Pub/Sub Message Contracts

### Topic: qa-agent-issues (Issue Detection)

```json
{
  "message_id": "uuid",
  "publish_time": "timestamp",
  "data": {
    "issue_id": "uuid",
    "source": "slack",
    "source_ref": "C123456/1705312200.123456",
    "title": "string",
    "description": "string",
    "category": "enum",
    "severity": "enum",
    "priority": "enum",
    "application_ids": ["uuid"],
    "service_ids": ["uuid"],
    "environment": "string",
    "error_message": "string?",
    "endpoints": ["string"],
    "reproduction_info": "string?",
    "detected_at": "timestamp",
    "correlation_id": "uuid"
  },
  "attributes": {
    "issue_id": "uuid",
    "correlation_id": "uuid",
    "source": "slack",
    "priority": "P1"
  }
}
```

### Topic: qa-agent-workflows (Workflow Events)

```json
{
  "message_id": "uuid",
  "publish_time": "timestamp",
  "data": {
    "event_type": "workflow_started|workflow_completed|workflow_failed|child_workflow_started|child_workflow_completed|approval_required",
    "workflow_id": "string",
    "issue_id": "uuid",
    "correlation_id": "uuid",
    "parent_workflow_id": "string?",
    "timestamp": "timestamp",
    "payload": {...}
  },
  "attributes": {
    "event_type": "string",
    "issue_id": "uuid",
    "workflow_id": "string"
  }
}
```

## Database Contracts (PostgreSQL)

### Tables

#### issues
```sql
CREATE TABLE issues (
    issue_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source VARCHAR(50) NOT NULL,
    source_ref VARCHAR(255) NOT NULL,
    title VARCHAR(500) NOT NULL,
    description TEXT,
    category VARCHAR(50) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    priority VARCHAR(10) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'DETECTED',
    application_ids UUID[] NOT NULL DEFAULT '{}',
    service_ids UUID[] NOT NULL DEFAULT '{}',
    environment VARCHAR(50),
    error_message TEXT,
    endpoints TEXT[] DEFAULT '{}',
    reproduction_info TEXT,
    workflow_id VARCHAR(255),
    correlation_id UUID NOT NULL,
    parent_issue_id UUID REFERENCES issues(issue_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    UNIQUE(source, source_ref)
);

CREATE INDEX idx_issues_status ON issues(status);
CREATE INDEX idx_issues_correlation ON issues(correlation_id);
CREATE INDEX idx_issues_application ON issues USING GIN(application_ids);
CREATE INDEX idx_issues_service ON issues USING GIN(service_ids);
```

#### issue_lifecycle
```sql
CREATE TABLE issue_lifecycle (
    id BIGSERIAL PRIMARY KEY,
    issue_id UUID NOT NULL REFERENCES issues(issue_id),
    from_state VARCHAR(30),
    to_state VARCHAR(30) NOT NULL,
    actor VARCHAR(100) NOT NULL,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_issue_lifecycle_issue ON issue_lifecycle(issue_id);
```

#### applications
```sql
CREATE TABLE applications (
    application_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(200) NOT NULL UNIQUE,
    description TEXT,
    business_owner VARCHAR(100),
    technical_owner VARCHAR(100),
    slack_channels TEXT[] DEFAULT '{}',
    github_repos TEXT[] DEFAULT '{}',
    confluence_spaces TEXT[] DEFAULT '{}',
    tech_stack TEXT[] DEFAULT '{}',
    environments TEXT[] DEFAULT '{}',
    test_suites TEXT[] DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

#### services
```sql
CREATE TABLE services (
    service_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(200) NOT NULL,
    application_id UUID NOT NULL REFERENCES applications(application_id),
    api_endpoints TEXT[] DEFAULT '{}',
    repository VARCHAR(500),
    runtime VARCHAR(100),
    database_dependencies TEXT[] DEFAULT '{}',
    cache_dependencies TEXT[] DEFAULT '{}',
    messaging_dependencies TEXT[] DEFAULT '{}',
    external_integrations TEXT[] DEFAULT '{}',
    ownership VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(application_id, name)
);

CREATE INDEX idx_services_application ON services(application_id);
```

#### dependencies
```sql
CREATE TABLE dependencies (
    dependency_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_type VARCHAR(30) NOT NULL,  -- application, service
    source_id UUID NOT NULL,
    target_type VARCHAR(30) NOT NULL,  -- service, database, cache, messaging, external_api
    target_id UUID NOT NULL,
    relationship VARCHAR(200),
    criticality VARCHAR(20) NOT NULL DEFAULT 'medium',
    version VARCHAR(50),
    environments TEXT[] DEFAULT '{}',
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(source_type, source_id, target_type, target_id)
);

CREATE INDEX idx_dependencies_source ON dependencies(source_type, source_id);
CREATE INDEX idx_dependencies_target ON dependencies(target_type, target_id);
```

#### environments
```sql
CREATE TABLE environments (
    environment_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL UNIQUE,
    display_name VARCHAR(200),
    type VARCHAR(30) NOT NULL,  -- qa, integration, staging, production
    application_versions JSONB DEFAULT '{}',  -- {app_id: version}
    service_versions JSONB DEFAULT '{}',      -- {service_id: version}
    config_references JSONB DEFAULT '{}',
    database_dependencies JSONB DEFAULT '{}',
    messaging_dependencies JSONB DEFAULT '{}',
    credentials_refs JSONB DEFAULT '{}',
    test_fixtures JSONB DEFAULT '{}',
    health_checks JSONB DEFAULT '{}',
    automation_capabilities JSONB DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

#### test_executions
```sql
CREATE TABLE test_executions (
    execution_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    issue_id UUID NOT NULL REFERENCES issues(issue_id),
    workflow_id VARCHAR(255),
    test_type VARCHAR(30) NOT NULL,  -- api, integration, ui, database, event
    target_service_id UUID REFERENCES services(service_id),
    environment VARCHAR(50) NOT NULL,
    test_selection_criteria JSONB DEFAULT '{}',
    status VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    results JSONB DEFAULT '{}',
    evidence JSONB DEFAULT '{}',
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_test_executions_issue ON test_executions(issue_id);
CREATE INDEX idx_test_executions_workflow ON test_executions(workflow_id);
```

#### generated_tests
```sql
CREATE TABLE generated_tests (
    test_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    issue_id UUID NOT NULL REFERENCES issues(issue_id),
    execution_id UUID REFERENCES test_executions(execution_id),
    service_id UUID NOT NULL REFERENCES services(service_id),
    test_type VARCHAR(30) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    test_code TEXT NOT NULL,
    detects_defect BOOLEAN NOT NULL DEFAULT FALSE,
    validation_status VARCHAR(30) DEFAULT 'PENDING',
    pr_url VARCHAR(500),
    pr_status VARCHAR(30),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    validated_at TIMESTAMPTZ
);

CREATE INDEX idx_generated_tests_issue ON generated_tests(issue_id);
```

#### flaky_test_stats
```sql
CREATE TABLE flaky_test_stats (
    id BIGSERIAL PRIMARY KEY,
    test_file_path VARCHAR(500) NOT NULL,
    test_function VARCHAR(200) NOT NULL,
    service_id UUID REFERENCES services(service_id),
    total_runs INTEGER NOT NULL DEFAULT 0,
    failed_runs INTEGER NOT NULL DEFAULT 0,
    flake_rate DECIMAL(5,4) NOT NULL DEFAULT 0,
    last_run_at TIMESTAMPTZ,
    last_failed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(test_file_path, test_function, service_id)
);
```

## LangGraph Agent Contracts

### State Schema
```python
class AgentState(TypedDict):
    issue_id: str
    correlation_id: str
    workflow_id: str
    current_agent: str
    issue_data: IssueData
    investigation_findings: InvestigationFindings
    affected_services: List[ServiceInfo]
    environment: EnvironmentProfile
    reproduction_result: ReproductionResult
    existing_tests: List[TestInfo]
    coverage_gaps: List[CoverageGap]
    generated_tests: List[GeneratedTest]
    validation_results: List[ValidationResult]
    report: ReportData
    errors: List[ErrorInfo]
    human_approval_needed: bool
    human_approval_response: Optional[ApprovalResponse]
```

### Agent Interfaces

Each agent implements:
```python
class BaseAgent(ABC):
    @abstractmethod
    async def execute(self, state: AgentState) -> AgentState:
        """Execute agent logic and return updated state."""
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """Return agent name for routing."""
        pass
    
    @abstractmethod
    def get_required_tools(self) -> List[str]:
        """Return list of tool names this agent needs."""
        pass
```

### Tool Contracts

Tools are registered with:
```python
@tool
async def tool_name(
    param1: Annotated[str, "Description"],
    param2: Annotated[int, "Description"] = 10
) -> ToolResult:
    """
    Tool description for LLM.
    
    Returns:
        ToolResult with success/data/error fields
    """
```

## Error Handling Contracts

### Standard Error Response
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable message",
    "details": {},
    "correlation_id": "uuid",
    "timestamp": "timestamp"
  }
}
```

### Error Codes
- `VALIDATION_ERROR` - Request validation failed
- `NOT_FOUND` - Resource not found
- `CONFLICT` - Resource conflict (duplicate)
- `UNAUTHORIZED` - Authentication required
- `FORBIDDEN` - Insufficient permissions
- `INTERNAL_ERROR` - Unexpected server error
- `EXTERNAL_SERVICE_ERROR` - Downstream service failure
- `WORKFLOW_TIMEOUT` - Temporal workflow timeout
- `ACTIVITY_FAILURE` - Temporal activity failure
- `HUMAN_APPROVAL_REQUIRED` - Workflow paused for approval
- `RATE_LIMITED` - Too many requests

## Observability Contracts

### OpenTelemetry Attributes
All spans must include:
- `issue_id` - UUID
- `workflow_id` - String
- `correlation_id` - UUID
- `agent_name` - String (for agent spans)
- `activity_name` - String (for activity spans)
- `service.name` - "qa-agent"
- `deployment.environment` - "development|staging|production"

### Structured Log Format
```json
{
  "timestamp": "2024-01-15T10:30:00.123Z",
  "level": "INFO",
  "logger": "qa_agent.workflows.investigation",
  "message": "Starting investigation for issue",
  "issue_id": "uuid",
  "workflow_id": "string",
  "correlation_id": "uuid",
  "agent": "investigation",
  "duration_ms": 150
}
```