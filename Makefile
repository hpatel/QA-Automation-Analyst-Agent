# Makefile for QA Agent Platform
# Common development tasks

.PHONY: help install test lint format typecheck build run-api run-worker db-upgrade db-downgrade db-revision clean

# Default target
help:
	@echo "QA Agent Platform - Development Commands"
	@echo ""
	@echo "Setup:"
	@echo "  install          Install dependencies with uv"
	@echo "  install-dev      Install dependencies with dev extras"
	@echo "  pre-commit       Install pre-commit hooks"
	@echo ""
	@echo "Development:"
	@echo "  run-api          Run API server locally"
	@echo "  run-worker       Run Temporal worker locally"
	@echo "  run-all          Run all services with docker-compose"
	@echo ""
	@echo "Testing:"
	@echo "  test             Run all tests"
	@echo "  test-unit        Run unit tests only"
	@echo "  test-integration Run integration tests only"
	@echo "  test-e2e         Run end-to-end tests only"
	@echo "  test-cov         Run tests with coverage report"
	@echo ""
	@echo "Code Quality:"
	@echo "  lint             Run ruff linter"
	@echo "  format           Format code with ruff"
	@echo "  typecheck        Run mypy type checker"
	@echo "  check            Run all code quality checks"
	@echo ""
	@echo "Database:"
	@echo "  db-upgrade       Apply database migrations"
	@echo "  db-downgrade     Revert last migration"
	@echo "  db-revision      Create new migration revision"
	@echo "  db-history       Show migration history"
	@echo ""
	@echo "Docker:"
	@echo "  build-api        Build API Docker image"
	@echo "  build-worker     Build Worker Docker image"
	@echo "  build-all        Build all Docker images"
	@echo "  push-api         Push API image to registry"
	@echo "  push-worker      Push Worker image to registry"
	@echo ""
	@echo "Cleanup:"
	@echo "  clean            Clean build artifacts and caches"

# Setup
install:
	uv sync --frozen

install-dev:
	uv sync --frozen --all-extras

pre-commit:
	uv run pre-commit install

# Development
run-api:
	uv run python -m qa_agent.api.main

run-worker:
	uv run python -m qa_agent.workers.main

run-all:
	docker-compose up -d

# Testing
test:
	uv run pytest

test-unit:
	uv run pytest tests/unit -v

test-integration:
	uv run pytest tests/integration -v

test-e2e:
	uv run pytest tests/e2e -v

test-cov:
	uv run pytest --cov=src/qa_agent --cov-report=html --cov-report=term

# Code Quality
lint:
	uv run ruff check src/ tests/

format:
	uv run ruff format src/ tests/

typecheck:
	uv run mypy src/

check: lint format typecheck

# Database
db-upgrade:
	uv run alembic upgrade head

db-downgrade:
	uv run alembic downgrade -1

db-revision:
	@read -p "Migration message: " msg; \
	uv run alembic revision --autogenerate -m "$$msg"

db-history:
	uv run alembic history

# Docker
REGISTRY ?= us-central1-docker.pkg.dev/qa-analyst-agent/qa-agent-docker
TAG ?= latest

build-api:
	docker build -f Dockerfile.api -t $(REGISTRY)/qa-agent-api:$(TAG) .

build-worker:
	docker build -f Dockerfile.worker -t $(REGISTRY)/qa-agent-worker:$(TAG) .

build-all: build-api build-worker

push-api:
	docker push $(REGISTRY)/qa-agent-api:$(TAG)

push-worker:
	docker push $(REGISTRY)/qa-agent-worker:$(TAG)

push-all: push-api push-worker

# Cleanup
clean:
	rm -rf __pycache__ .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete