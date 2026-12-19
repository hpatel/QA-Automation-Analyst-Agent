# QA Agent Platform

Autonomous AI-powered QA automation platform that monitors Slack, investigates application issues, identifies affected services, reproduces defects, executes regression tests, generates missing automated tests, and reports findings to engineering teams.

## Architecture Overview

The platform consists of:

- **Slack Monitoring Worker** - Monitors Slack channels for potential defects
- **Issue Intake & Normalization** - Processes and normalizes issue reports
- **Temporal Workflow Orchestrator** - Manages durable, retryable investigation workflows
- **LangGraph Multi-Agent System** - Coordinates specialized agents for investigation
- **Application & Service Registry** - PostgreSQL-backed registry of applications, services, and dependencies
- **Environment Management** - Selects and prepares QA/integration environments
- **Test Execution Framework** - Runs API, integration, and UI tests (Pytest, Playwright, Requests)
- **Knowledge Management** - Semantic retrieval via Pinecone, authoritative storage in PostgreSQL/GCS
- **Reporting Service** - Aggregates results and updates Slack/Jira

## Technology Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.11+ |
| API Framework | FastAPI |
| Workflow Orchestration | Temporal |
| Agent Orchestration | LangGraph |
| LLM | Google Gemini |
| Database | Cloud SQL PostgreSQL |
| Vector Database | Pinecone |
| Message Queue | Google Pub/Sub |
| Cloud | GCP |
| Compute | GKE Autopilot |
| Artifacts | Google Cloud Storage |
| Secrets | Google Secret Manager |
| UI Automation | Playwright |
| API Automation | Pytest + Requests |
| Observability | OpenTelemetry, Langfuse |

## Quick Start

### Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) (fast Python package manager)
- Docker & Docker Compose
- GCP account (for cloud development)

### Local Development

1. **Clone and install dependencies:**
```bash
git clone https://github.com/hpatel/QA-Automation-Analyst-Agent.git
cd QA-Automation-Analyst-Agent
uv sync --all-extras
```

2. **Configure environment:**
```bash
cp .env.example .env
# Edit .env with your configuration
```

3. **Start local services:**
```bash
docker-compose up -d
```

4. **Run database migrations:**
```bash
uv run alembic upgrade head
```

5. **Start the API server:**
```bash
uv run python -m qa_agent.api.main
```

6. **Start the worker (in another terminal):**
```bash
uv run python -m qa_agent.workers.main
```

### Cloud Development

See [GCP Setup Guide](docs/development/gcp-setup.md) for detailed instructions on setting up the GCP development environment.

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
│   ├── unit/                 # Unit tests
│   ├── integration/          # Integration tests
│   └── e2e/                  # End-to-end tests
├── config/                   # Environment-specific configs
├── docs/                     # Documentation
├── k8s/                      # Kubernetes manifests
├── scripts/                  # Operational scripts
├── docker-compose.yml        # Local development stack
├── Dockerfile.api            # API service image
├── Dockerfile.worker         # Worker service image
├── pyproject.toml            # Project metadata and dependencies
└── uv.lock                   # Locked dependencies
```

## Development Conventions

See [Development Conventions](docs/development/conventions.md) for coding standards, testing practices, Git workflow, and more.

## Architecture Documentation

- [Architecture Overview](docs/architecture/overview.md)
- [Component Contracts](docs/architecture/component-contracts.md)

## CI/CD

GitHub Actions workflow runs on every push/PR:
- Linting & type checking (ruff, mypy)
- Unit tests
- Integration tests (with PostgreSQL, Temporal)
- Docker image builds
- Security scanning (pip-audit)

## Deployment

### Build Images
```bash
docker build -f Dockerfile.api -t qa-agent-api:v0.1.0 .
docker build -f Dockerfile.worker -t qa-agent-worker:v0.1.0 .
```

### Deploy to GKE
```bash
# Push to Artifact Registry
docker push us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker/qa-agent-api:v0.1.0
docker push us-central1-docker.pkg.dev/qa-analyst-agent-517400/qa-agent-docker/qa-agent-worker:v0.1.0

# Apply Kubernetes manifests
kubectl apply -f k8s/
```

## License

MIT License - see LICENSE file for details.