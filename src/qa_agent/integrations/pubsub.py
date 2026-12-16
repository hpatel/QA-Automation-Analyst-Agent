"""Google Pub/Sub integration for QA Agent."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from google.cloud import pubsub_v1
from google.cloud.pubsub_v1.subscriber.message import Message

from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger
from qa_agent.shared.schemas import IssueCategory, IssuePriority, IssueSeverity

logger = get_logger(__name__)


@dataclass
class IssueMessage:
    """Normalized issue message for Pub/Sub."""
    issue_id: UUID
    source: str
    source_ref: str
    title: str
    description: str | None
    category: IssueCategory
    severity: IssueSeverity
    priority: IssuePriority
    application_ids: list[UUID]
    service_ids: list[UUID]
    environment: str | None
    error_message: str | None
    endpoints: list[str]
    reproduction_info: str | None
    detected_at: datetime
    correlation_id: UUID

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for publishing."""
        return {
            "issue_id": str(self.issue_id),
            "source": self.source,
            "source_ref": self.source_ref,
            "title": self.title,
            "description": self.description,
            "category": self.category.value,
            "severity": self.severity.value,
            "priority": self.priority.value,
            "application_ids": [str(a) for a in self.application_ids],
            "service_ids": [str(s) for s in self.service_ids],
            "environment": self.environment,
            "error_message": self.error_message,
            "endpoints": self.endpoints,
            "reproduction_info": self.reproduction_info,
            "detected_at": self.detected_at.isoformat(),
            "correlation_id": str(self.correlation_id),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "IssueMessage":
        """Create from dictionary."""
        return cls(
            issue_id=UUID(data["issue_id"]),
            source=data["source"],
            source_ref=data["source_ref"],
            title=data["title"],
            description=data.get("description"),
            category=IssueCategory(data["category"]),
            severity=IssueSeverity(data["severity"]),
            priority=IssuePriority(data["priority"]),
            application_ids=[UUID(a) for a in data.get("application_ids", [])],
            service_ids=[UUID(s) for s in data.get("service_ids", [])],
            environment=data.get("environment"),
            error_message=data.get("error_message"),
            endpoints=data.get("endpoints", []),
            reproduction_info=data.get("reproduction_info"),
            detected_at=datetime.fromisoformat(data["detected_at"]),
            correlation_id=UUID(data["correlation_id"]),
        )


class PubSubClient:
    """Pub/Sub client for publishing and consuming messages."""

    def __init__(self):
        self.settings = get_settings()
        self._publisher: pubsub_v1.PublisherClient | None = None
        self._subscriber: pubsub_v1.SubscriberClient | None = None

    @property
    def publisher(self) -> pubsub_v1.PublisherClient:
        """Get or create publisher client."""
        if self._publisher is None:
            self._publisher = pubsub_v1.PublisherClient()
        return self._publisher

    @property
    def subscriber(self) -> pubsub_v1.SubscriberClient:
        """Get or create subscriber client."""
        if self._subscriber is None:
            self._subscriber = pubsub_v1.SubscriberClient()
        return self._subscriber

    def _topic_path(self, topic: str) -> str:
        """Get full topic path."""
        return self.publisher.topic_path(self.settings.pubsub.project_id, topic)

    def _subscription_path(self, subscription: str) -> str:
        """Get full subscription path."""
        return self.subscriber.subscription_path(self.settings.pubsub.project_id, subscription)

    async def publish_issue(self, message: IssueMessage) -> str:
        """Publish an issue message to the issues topic."""
        topic_path = self._topic_path(self.settings.pubsub.topic_issues)

        data = json.dumps(message.to_dict()).encode("utf-8")
        attributes = {
            "issue_id": str(message.issue_id),
            "correlation_id": str(message.correlation_id),
            "source": message.source,
            "priority": message.priority.value,
        }

        future = self.publisher.publish(topic_path, data, **attributes)
        message_id = future.result()

        logger.info(
            "Published issue message",
            issue_id=str(message.issue_id),
            message_id=message_id,
            topic=self.settings.pubsub.topic_issues,
        )

        return message_id

    async def publish_workflow_event(
        self,
        event_type: str,
        workflow_id: str,
        issue_id: UUID,
        correlation_id: UUID,
        parent_workflow_id: str | None = None,
        payload: dict | None = None,
    ) -> str:
        """Publish a workflow event to the workflows topic."""
        topic_path = self._topic_path(self.settings.pubsub.topic_workflows)

        data = json.dumps({
            "event_type": event_type,
            "workflow_id": workflow_id,
            "issue_id": str(issue_id),
            "correlation_id": str(correlation_id),
            "parent_workflow_id": parent_workflow_id,
            "timestamp": datetime.utcnow().isoformat(),
            "payload": payload or {},
        }).encode("utf-8")

        attributes = {
            "event_type": event_type,
            "issue_id": str(issue_id),
            "workflow_id": workflow_id,
        }
        if parent_workflow_id:
            attributes["parent_workflow_id"] = parent_workflow_id

        future = self.publisher.publish(topic_path, data, **attributes)
        message_id = future.result()

        logger.info(
            "Published workflow event",
            event_type=event_type,
            workflow_id=workflow_id,
            message_id=message_id,
        )

        return message_id

    def subscribe_to_issues(
        self,
        callback: Callable[[IssueMessage], Any],
        subscription: str | None = None,
    ) -> pubsub_v1.subscriber.futures.StreamingPullFuture:
        """Subscribe to issue messages."""
        sub_name = subscription or self.settings.pubsub.subscription_worker
        subscription_path = self._subscription_path(sub_name)

        def message_handler(message: Message) -> None:
            try:
                data = json.loads(message.data.decode("utf-8"))
                issue_message = IssueMessage.from_dict(data)

                # Call the callback
                callback(issue_message)

                # Acknowledge the message
                message.ack()

                logger.info(
                    "Processed issue message",
                    issue_id=str(issue_message.issue_id),
                )
            except Exception as e:
                logger.error(
                    "Failed to process issue message",
                    error=str(e),
                    message_id=message.message_id,
                )
                # Nack to allow retry
                message.nack()

        streaming_pull_future = self.subscriber.subscribe(
            subscription_path, callback=message_handler
        )

        logger.info("Subscribed to issues", subscription=sub_name)

        return streaming_pull_future

    def close(self) -> None:
        """Close clients."""
        if self._publisher:
            self._publisher.transport.close()
        if self._subscriber:
            self._subscriber.transport.close()


# Global client instance
_pubsub_client: PubSubClient | None = None


def get_pubsub_client() -> PubSubClient:
    """Get the global Pub/Sub client instance."""
    global _pubsub_client
    if _pubsub_client is None:
        _pubsub_client = PubSubClient()
    return _pubsub_client
