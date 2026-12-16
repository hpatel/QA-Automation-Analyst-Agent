"""Integration tests for Pub/Sub integration."""

from datetime import datetime
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest

from qa_agent.integrations.pubsub import IssueMessage, PubSubClient
from qa_agent.shared.schemas import IssueCategory, IssuePriority, IssueSeverity


@pytest.fixture
def mock_publisher():
    """Mock Pub/Sub publisher."""
    with patch("qa_agent.integrations.pubsub.pubsub_v1.PublisherClient") as mock:
        publisher = MagicMock()
        future = MagicMock()
        future.result.return_value = "message-id-123"
        publisher.publish.return_value = future
        publisher.topic_path.return_value = "projects/test-project/topics/test-issues"
        mock.return_value = publisher
        yield publisher


@pytest.fixture
def mock_subscriber():
    """Mock Pub/Sub subscriber."""
    with patch("qa_agent.integrations.pubsub.pubsub_v1.SubscriberClient") as mock:
        subscriber = MagicMock()
        streaming_future = MagicMock()
        subscriber.subscribe.return_value = streaming_future
        subscriber.subscription_path.return_value = "projects/test-project/subscriptions/test-sub"
        mock.return_value = subscriber
        yield subscriber


@pytest.fixture
def sample_issue_message():
    """Create a sample issue message."""
    return IssueMessage(
        issue_id=uuid4(),
        source="slack",
        source_ref="C123/1234567890.123456",
        title="Test Issue",
        description="Test description",
        category=IssueCategory.APPLICATION_DEFECT,
        severity=IssueSeverity.HIGH,
        priority=IssuePriority.P1,
        application_ids=[uuid4()],
        service_ids=[uuid4()],
        environment="staging",
        error_message="Error details",
        endpoints=["/api/test"],
        reproduction_info="Steps to reproduce",
        detected_at=datetime.utcnow(),
        correlation_id=uuid4(),
    )


class TestIssueMessage:
    """Tests for IssueMessage serialization."""

    def test_to_dict(self, sample_issue_message):
        """Test converting to dictionary."""
        data = sample_issue_message.to_dict()

        assert data["issue_id"] == str(sample_issue_message.issue_id)
        assert data["source"] == "slack"
        assert data["title"] == "Test Issue"
        assert data["category"] == "application_defect"
        assert data["severity"] == "high"
        assert data["priority"] == "P1"
        assert len(data["application_ids"]) == 1
        assert len(data["service_ids"]) == 1

    def test_from_dict(self, sample_issue_message):
        """Test creating from dictionary."""
        data = sample_issue_message.to_dict()
        restored = IssueMessage.from_dict(data)

        assert restored.issue_id == sample_issue_message.issue_id
        assert restored.source == sample_issue_message.source
        assert restored.title == sample_issue_message.title
        assert restored.category == sample_issue_message.category
        assert restored.severity == sample_issue_message.severity
        assert restored.priority == sample_issue_message.priority


class TestPubSubClient:
    """Tests for PubSubClient."""

    @pytest.mark.asyncio
    async def test_publish_issue(self, mock_publisher, sample_issue_message):
        """Test publishing an issue message."""
        client = PubSubClient()
        client.settings.pubsub.project_id = "test-project"
        client.settings.pubsub.topic_issues = "test-issues"

        message_id = await client.publish_issue(sample_issue_message)

        assert message_id == "message-id-123"
        mock_publisher.publish.assert_called_once()

        # Verify call arguments
        call_args = mock_publisher.publish.call_args
        assert call_args is not None
        topic_path = call_args[0][0]
        assert "test-project" in topic_path
        assert "test-issues" in topic_path

    @pytest.mark.asyncio
    async def test_publish_workflow_event(self, mock_publisher):
        """Test publishing a workflow event."""
        client = PubSubClient()
        client.settings.pubsub.project_id = "test-project"
        client.settings.pubsub.topic_workflows = "test-workflows"

        issue_id = uuid4()
        correlation_id = uuid4()

        message_id = await client.publish_workflow_event(
            event_type="workflow_started",
            workflow_id="workflow-123",
            issue_id=issue_id,
            correlation_id=correlation_id,
            parent_workflow_id="parent-123",
            payload={"step": "triage"},
        )

        assert message_id == "message-id-123"
        mock_publisher.publish.assert_called_once()

    def test_subscribe_to_issues(self, mock_subscriber):
        """Test subscribing to issues."""
        client = PubSubClient()
        client.settings.pubsub.project_id = "test-project"
        client.settings.pubsub.subscription_worker = "test-sub"

        callback = MagicMock()
        future = client.subscribe_to_issues(callback)

        assert future is not None
        mock_subscriber.subscribe.assert_called_once()

        # Verify subscription path
        call_args = mock_subscriber.subscribe.call_args
        subscription_path = call_args[0][0]
        assert "test-project" in subscription_path
        assert "test-sub" in subscription_path

    def test_close(self, mock_publisher, mock_subscriber):
        """Test closing clients."""
        client = PubSubClient()
        # Access properties to create clients
        _ = client.publisher
        _ = client.subscriber

        client.close()

        mock_publisher.transport.close.assert_called_once()
        mock_subscriber.transport.close.assert_called_once()
