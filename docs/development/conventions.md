# QA Agent Platform - Development Conventions

## Coding Standards

### Python Version
- **Minimum**: Python 3.11
- **Target**: Python 3.11/3.12

### Formatting and Linting
- **Formatter**: Ruff (replaces Black, isort)
- **Linter**: Ruff (replaces Flake8, pyflakes, pycodestyle)
- **Type Checker**: MyPy (strict mode)
- **Line Length**: 100 characters
- **Quote Style**: Double quotes
- **Indent**: 4 spaces

### Ruff Configuration
```toml
[tool.ruff]
target-version = "py311"
line-length = 100
select = ["E", "W", "F", "I", "N", "UP", "B", "C4", "T20"]
ignore = ["E501", "B008"]
```

### MyPy Configuration
```toml
[tool.mypy]
python_version = "3.11"
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = true
disallow_incomplete_defs = true
check_untyped_defs = true
no_implicit_optional = true
strict_optional = true
```

### Import Organization
Ruff handles import sorting automatically with the `I` rule. Order:
1. Standard library imports
2. Third-party imports
3. Local application imports

### Type Hints
- **Required**: All function signatures (parameters and return types)
- **Style**: Use `from __future__ import annotations` for forward references
- **Generics**: Use `list[str]` not `List[str]` (Python 3.9+)
- **Unions**: Use `str | None` not `Optional[str]` (Python 3.10+)
- **TypedDict**: For dictionary shapes in agent state

### Docstrings
- **Style**: Google/NumPy style
- **Required**: All public modules, classes, functions, methods
- **Content**: Description, Args, Returns, Raises, Example

```python
async def investigate_issue(issue_id: str, correlation_id: str) -> InvestigationResult:
    """Investigate an issue by gathering evidence from external systems.
    
    Args:
        issue_id: Unique identifier for the issue.
        correlation_id: Correlation ID for tracing.
        
    Returns:
        InvestigationResult containing findings and evidence.
        
    Raises:
        InvestigationError: If evidence gathering fails.
        
    Example:
        >>> result = await investigate_issue("uuid-123", "corr-456")
        >>> print(result.findings)
    """
```

### Naming Conventions
| Element | Convention | Example |
|---------|------------|---------|
| Modules | snake_case | `test_execution.py` |
| Classes | PascalCase | `InvestigationAgent` |
| Functions/Methods | snake_case | `investigate_issue` |
| Constants | UPPER_SNAKE_CASE | `MAX_RETRY_ATTEMPTS` |
| Type Variables | PascalCase with `_T` suffix | `AgentState_T` |
| Private | Leading underscore | `_internal_helper` |
| Async Functions | Prefix with `async_` or suffix with `_async` | `async_fetch_logs` |

## Project Structure

```
qa-agent/
├── src/
│   └── qa_agent/
│       ├── api/              # FastAPI endpoints
│       ├── workflows/        # Temporal workflow definitions
│       ├── agents/           # LangGraph agents
│       ├── integrations/     # External system clients
│       ├── registry/         # Application/service registry
│       ├── knowledge/        # Knowledge management
│       ├── execution/        # Test execution framework
│       ├── shared/           # Common utilities, config, schemas
│       └── workers/          # Worker entry points
├── tests/
│   ├── unit/                 # Unit tests (fast, isolated)
│   ├── integration/          # Integration tests (require services)
│   └── e2e/                  # End-to-end tests (full workflows)
├── config/                   # Environment-specific configs
├── docs/                     # Documentation
├── scripts/                  # Operational scripts
├── docker-compose.yml        # Local development stack
├── Dockerfile.api            # API service image
├── Dockerfile.worker         # Worker service image
├── pyproject.toml            # Project metadata and dependencies
├── uv.lock                   # Locked dependencies
└── README.md
```

## Module Organization

### Each Module Should Have:
```
module_name/
├── __init__.py           # Public exports
├── models.py             # Pydantic models, dataclasses
├── service.py            # Business logic
├── repository.py         # Data access (if applicable)
├── client.py             # External API clients (if applicable)
└── exceptions.py         # Custom exceptions
```

### Shared Module Structure:
```
shared/
├── __init__.py
├── config.py             # Configuration management
├── schemas.py            # Shared Pydantic schemas
├── exceptions.py         # Base exceptions
├── logging.py            # Structured logging setup
├── tracing.py            # OpenTelemetry setup
├── database.py           # Database connection/session
├── pubsub.py             # Pub/Sub client
├── storage.py            # GCS client
└── utils.py              # Common utilities
```

## Testing Conventions

### Test Organization
```
tests/
├── unit/
│   ├── test_shared/
│   ├── test_api/
│   ├── test_workflows/
│   ├── test_agents/
│   ├── test_integrations/
│   ├── test_registry/
│   ├── test_knowledge/
│   └── test_execution/
├── integration/
│   ├── test_database/
│   ├── test_temporal/
│   ├── test_pubsub/
│   └── test_external_apis/
└── e2e/
    ├── test_issue_workflow.py
    └── test_test_generation.py
```

### Test Naming
- **Files**: `test_<module>_<functionality>.py`
- **Classes**: `Test<ClassName>` or `Test<Functionality>`
- **Functions**: `test_<scenario>_<expected_outcome>`

```python
class TestInvestigationAgent:
    async def test_investigate_issue_returns_findings_when_jira_available(self):
        pass
    
    async def test_investigate_issue_handles_missing_confluence_gracefully(self):
        pass
```

### Test Fixtures
- **Location**: `tests/conftest.py` for shared fixtures
- **Module-specific**: `tests/unit/test_module/conftest.py`
- **Naming**: Descriptive, scoped appropriately

### Mocking
- Use `pytest-mock` (`mocker` fixture)
- Mock at the boundary (external clients, not internal functions)
- Prefer fakes over mocks for complex dependencies

### Async Tests
- Use `pytest-asyncio` with `asyncio_mode = "auto"`
- All async tests must be `async def`
- Use `async with` for async context managers

### Coverage
- **Target**: ≥80% for unit tests
- **Exclude**: Migrations, generated code, test files
- **Report**: XML for CI, HTML for local

## Git Conventions

### Branch Naming
| Type | Pattern | Example |
|------|---------|---------|
| Feature | `feature/<short-description>` | `feature/slack-monitoring` |
| Bugfix | `fix/<short-description>` | `fix/temporal-timeout` |
| Refactor | `refactor/<short-description>` | `refactor/agent-state` |
| Docs | `docs/<short-description>` | `docs/architecture-overview` |
| Chore | `chore/<short-description>` | `chore/update-dependencies` |
| Release | `release/v<version>` | `release/v0.1.0` |

### Commit Messages
Follow Conventional Commits:
```
<type>(<scope>): <description>

[optional body]

[optional footer]
```

Types: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf`, `ci`

Examples:
```
feat(api): add issue creation endpoint
fix(workflows): handle activity timeout in reproduction
refactor(agents): extract common investigation logic
docs(architecture): add component contracts
test(registry): add service dependency tests
chore(deps): update temporalio to 1.4.0
```

### Pull Requests
- **Title**: Follow commit message format
- **Description**: Include motivation, changes, testing done
- **Size**: Prefer small, focused PRs (<400 lines changed)
- **Reviews**: Require 1 approval for feature branches
- **Checks**: All CI checks must pass

### Merge Strategy
- **Main branch**: Protected, require PR + checks
- **Develop branch**: Integration branch for features
- **Merge**: Squash and merge for feature branches
- **Release**: Merge develop → main with release commit

## Logging Conventions

### Structured Logging
Use `structlog` with JSON output:
```python
import structlog

logger = structlog.get_logger(__name__)

logger.info(
    "Starting investigation",
    issue_id=issue_id,
    correlation_id=correlation_id,
    agent="investigation"
)
```

### Log Levels
- **DEBUG**: Detailed diagnostic information
- **INFO**: General operational events
- **WARNING**: Unexpected but handled situations
- **ERROR**: Failed operations requiring attention
- **CRITICAL**: System-level failures

### Required Fields
All log entries must include:
- `timestamp` (ISO 8601)
- `level`
- `logger` (module name)
- `message`
- `issue_id` (when in issue context)
- `workflow_id` (when in workflow context)
- `correlation_id` (when available)

### Redaction
Never log:
- API keys, tokens, passwords
- PII (emails, names, IDs)
- Full request/response bodies (use hashes/IDs instead)

## Configuration Conventions

### Environment Variables
- **Prefix**: `QA_AGENT_` for application-specific
- **Standard**: Use standard names for common tools (e.g., `DATABASE_URL`)
- **Secrets**: Never in code, always from Secret Manager or `.env` (dev only)

### Configuration Loading Priority
1. Default values (in code)
2. `.env` file (local development)
3. Environment variables
4. Secret Manager (production)

### Config Validation
- Use Pydantic Settings for validation
- Fail fast on invalid configuration
- Document all settings in `.env.example`

## Dependency Management

### Adding Dependencies
```bash
# Production dependency
uv add package-name

# Development dependency
uv add --dev package-name

# Optional dependency group
uv add --optional docs package-name
```

### Updating Dependencies
```bash
# Update all to latest compatible
uv lock --upgrade

# Update specific package
uv lock --upgrade-package package-name
```

### Lock File
- **Commit**: `uv.lock` to repository
- **Sync**: Run `uv sync` after pulling changes
- **CI**: Use `uv sync --frozen` for reproducible builds

## Docker Conventions

### Multi-Stage Builds
- **Builder stage**: Install dependencies, compile
- **Runtime stage**: Copy only necessary artifacts
- **Non-root user**: Always run as non-root
- **Health checks**: Include in all service images

### Image Tags
- **Latest**: `qa-agent-api:latest`, `qa-agent-worker:latest`
- **Version**: `qa-agent-api:v0.1.0`
- **Git SHA**: `qa-agent-api:abc1234`

### Base Images
- **Python**: `python:3.11-slim`
- **Distroless**: Consider for production (smaller attack surface)

## Observability Conventions

### Tracing
- **Library**: OpenTelemetry
- **Exporter**: OTLP to collector
- **Sampling**: 100% for development, 10% for production
- **Span Names**: `<operation>.<sub-operation>` (e.g., `workflow.investigate`)

### Metrics
- **Prefix**: `qa_agent_`
- **Types**: Counter, Histogram, Gauge
- **Labels**: Low cardinality only (service, environment, status)

### Alerting
- **Latency**: p99 > 5s for API, > 30min for workflows
- **Errors**: Rate > 1% for 5min
- **Availability**: < 99.9% for 15min

## Security Conventions

### Secrets Management
- **Development**: `.env` file (gitignored)
- **Production**: Google Secret Manager
- **Rotation**: Automated for long-lived secrets
- **Access**: Least privilege, service accounts per component

### Input Validation
- **All inputs**: Validate at API boundary
- **Pydantic**: Use for request/response validation
- **Sanitization**: For user-controlled data in logs/queries

### Dependencies
- **Scanning**: `pip-audit` in CI
- **Updates**: Monthly review of vulnerabilities
- **Pinning**: Use lock file, avoid loose version specs

## Documentation Conventions

### Code Documentation
- **Modules**: Docstring at top of file
- **Classes**: Docstring with purpose, attributes
- **Functions**: Google-style docstrings
- **Types**: Type hints as primary documentation

### Architecture Documentation
- **Location**: `docs/architecture/`
- **Format**: Markdown with Mermaid diagrams
- **Update**: With every architectural change

### API Documentation
- **OpenAPI**: Auto-generated from FastAPI
- **Examples**: Include in endpoint docstrings
- **Versioning**: URL path versioning (`/api/v1/`)

## Performance Conventions

### Database
- **Connection Pooling**: Use SQLAlchemy async pool
- **Queries**: Use `selectinload` for relationships
- **Indexes**: Add for common query patterns
- **Migrations**: Always backward compatible

### Caching
- **Strategy**: Cache-aside for read-heavy data
- **TTL**: Appropriate to data volatility
- **Invalidation**: Event-driven where possible

### Concurrency
- **Async**: Use `asyncio` for I/O-bound operations
- **Workers**: Configure based on CPU cores
- **Batching**: Batch external API calls

## Error Handling Conventions

### Exception Hierarchy
```python
class QAAgentError(Exception):
    """Base exception for QA Agent Platform."""
    pass

class ValidationError(QAAgentError):
    """Input validation failed."""
    pass

class NotFoundError(QAAgentError):
    """Resource not found."""
    pass

class ExternalServiceError(QAAgentError):
    """Downstream service failure."""
    pass

class WorkflowError(QAAgentError):
    """Temporal workflow/activity error."""
    pass
```

### Error Handling Patterns
- **Activities**: Raise specific exceptions for retry logic
- **Workflows**: Use `workflow.continue_as_new` for long-running
- **API**: Map exceptions to HTTP status codes
- **Logging**: Log errors with full context (not stack traces in production)

## Code Review Checklist

- [ ] Code follows formatting/linting standards
- [ ] Type hints are complete and correct
- [ ] Tests cover new functionality
- [ ] Documentation updated
- [ ] No secrets or sensitive data
- [ ] Error handling is appropriate
- [ ] Logging includes correlation IDs
- [ ] Performance considerations addressed
- [ ] Security implications considered
- [ ] Breaking changes documented