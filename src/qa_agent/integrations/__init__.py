"""Integrations module - External system integrations (Slack, Jira, GitHub, Confluence, GCP)."""

from qa_agent.integrations.intake import DeduplicationService, IntakeResult, IssueIntakeService
from qa_agent.integrations.pubsub import IssueMessage, PubSubClient, get_pubsub_client
from qa_agent.integrations.slack import SlackMonitor, SlackReporter

__all__ = [
    "IssueMessage",
    "PubSubClient",
    "get_pubsub_client",
    "SlackMonitor",
    "SlackReporter",
    "IssueIntakeService",
    "DeduplicationService",
    "IntakeResult",
]
