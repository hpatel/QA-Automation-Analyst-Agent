"""Shared test fixtures and configuration."""

from unittest.mock import AsyncMock

import pytest

from qa_agent.shared.config import Settings


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    import asyncio
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_settings():
    """Mock settings for testing."""
    return Settings(
        app_env="test",
        log_level="DEBUG",
        temporal__address="localhost:7233",
        temporal__namespace="qa-agent-test",
        database__host="localhost",
        database__port=5432,
        database__name="qa_agent_test",
        database__user="postgres",
        database__password="postgres",
        pubsub__project_id="test-project",
        pubsub__topic_issues="test-issues",
        pubsub__topic_workflows="test-workflows",
        pubsub__subscription_worker="test-worker-sub",
        storage__bucket_artifacts="test-artifacts",
        storage__bucket_test_results="test-results",
        pinecone__api_key="test-key",
        pinecone__environment="us-central1-gcp",
        pinecone__index_name="test-index",
        llm__model="gemini-1.5-flash",
        llm__temperature=0.1,
        llm__max_tokens=4096,
        slack__bot_token="test-token",
        slack__signing_secret="test-secret",
        slack__app_token="test-app-token",
        jira__url="https://test.atlassian.net",
        jira__username="test@test.com",
        jira__api_token="test-token",
        github__token="test-token",
        github__org="test-org",
        confluence__url="https://test.atlassian.net/wiki",
        confluence__username="test@test.com",
        confluence__api_token="test-token",
        observability__service_name="qa-agent-test",
        test_execution__pytest_timeout=60,
        test_execution__parallel_workers=2,
        feature_flags__enable_ui_automation=False,
        feature_flags__enable_test_generation=False,
        feature_flags__enable_pr_creation=False,
        feature_flags__enable_human_approval=True,
    )


@pytest.fixture
def mock_temporal_client():
    """Mock Temporal client."""
    client = AsyncMock()
    return client


@pytest.fixture
def mock_db_session():
    """Mock database session."""
    session = AsyncMock()
    return session


@pytest.fixture
def sample_issue_id():
    """Sample issue ID for tests."""
    from uuid import uuid4
    return uuid4()


@pytest.fixture
def sample_correlation_id():
    """Sample correlation ID for tests."""
    from uuid import uuid4
    return uuid4()


@pytest.fixture
def sample_application_id():
    """Sample application ID for tests."""
    from uuid import uuid4
    return uuid4()


@pytest.fixture
def sample_service_id():
    """Sample service ID for tests."""
    from uuid import uuid4
    return uuid4()
