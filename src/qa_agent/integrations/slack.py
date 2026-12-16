"""Slack integration for QA Agent."""

import re
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from slack_bolt.adapter.socket_mode.async_handler import AsyncSocketModeHandler
from slack_bolt.async_app import AsyncApp
from slack_sdk.errors import SlackApiError

from qa_agent.integrations.pubsub import IssueMessage, get_pubsub_client
from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class SlackIssueCandidate:
    """Potential issue detected from Slack."""
    channel_id: str
    thread_ts: str
    message_ts: str
    user_id: str
    text: str
    permalink: str
    detected_at: datetime


class SlackMonitor:
    """Monitors Slack channels for potential issues."""

    # Patterns that might indicate an issue
    ISSUE_PATTERNS = [
        r"\b(error|exception|fail|crash|bug|defect|issue|problem|broken|down|outage)\b",
        r"\b(500|502|503|504)\b",
        r"\b(timeout|latency|slow|performance|degraded)\b",
        r"\b(deploy|release|rollback|hotfix)\b",
        r"\b(investigat|look into|check|debug)\b",
    ]

    def __init__(self):
        self.settings = get_settings()
        self.app = AsyncApp(
            token=self.settings.slack.bot_token,
            signing_secret=self.settings.slack.signing_secret,
        )
        self.pubsub = get_pubsub_client()
        self._register_handlers()

    def _register_handlers(self) -> None:
        """Register Slack event handlers."""

        @self.app.event("message")
        async def handle_message(event, say, client):
            await self._process_message(event, client)

        @self.app.event("app_mention")
        async def handle_mention(event, say, client):
            await self._process_message(event, client)

    async def _process_message(self, event: dict, client) -> None:
        """Process a Slack message for potential issues."""
        # Skip bot messages
        if event.get("bot_id") or event.get("subtype") == "bot_message":
            return

        channel_id = event.get("channel")
        thread_ts = event.get("thread_ts") or event.get("ts")
        message_ts = event.get("ts")
        user_id = event.get("user")
        text = event.get("text", "")

        # Check if channel is monitored
        if channel_id not in self.settings.slack.channels_list:
            return

        # Check if message matches issue patterns
        if not self._is_potential_issue(text):
            return

        # Get permalink
        permalink = await self._get_permalink(client, channel_id, message_ts)

        candidate = SlackIssueCandidate(
            channel_id=channel_id,
            thread_ts=thread_ts,
            message_ts=message_ts,
            user_id=user_id,
            text=text,
            permalink=permalink,
            detected_at=datetime.utcnow(),
        )

        logger.info(
            "Potential issue detected",
            channel=channel_id,
            thread_ts=thread_ts,
            user=user_id,
        )

        # Publish to Pub/Sub for intake processing
        await self._publish_candidate(candidate)

    def _is_potential_issue(self, text: str) -> bool:
        """Check if text matches issue patterns."""
        text_lower = text.lower()
        for pattern in self.ISSUE_PATTERNS:
            if re.search(pattern, text_lower, re.IGNORECASE):
                return True
        return False

    async def _get_permalink(self, client, channel_id: str, message_ts: str) -> str:
        """Get permalink for a message."""
        try:
            result = await client.chat_getPermalink(channel=channel_id, message_ts=message_ts)
            return result["permalink"]
        except SlackApiError as e:
            logger.warning("Failed to get permalink", error=str(e))
            return f"https://slack.com/archives/{channel_id}/p{message_ts.replace('.', '')}"

    async def _publish_candidate(self, candidate: SlackIssueCandidate) -> None:
        """Publish issue candidate to Pub/Sub for intake processing."""
        # Create a normalized issue message
        # In a real implementation, this would go through an intake service
        # that does deduplication, classification, etc.

        issue_message = IssueMessage(
            issue_id=uuid4(),
            source="slack",
            source_ref=f"{candidate.channel_id}/{candidate.thread_ts}",
            title=self._extract_title(candidate.text),
            description=candidate.text,
            category="application_defect",  # Would be classified by intake
            severity="medium",  # Would be classified by intake
            priority="P2",  # Would be classified by intake
            application_ids=[],  # Would be identified by triage
            service_ids=[],  # Would be identified by triage
            environment=None,
            error_message=self._extract_error(candidate.text),
            endpoints=self._extract_endpoints(candidate.text),
            reproduction_info=None,
            detected_at=candidate.detected_at,
            correlation_id=uuid4(),
        )

        await self.pubsub.publish_issue(issue_message)

    def _extract_title(self, text: str) -> str:
        """Extract a title from the message text."""
        # Take first line or first 100 chars
        lines = text.strip().split("\n")
        title = lines[0] if lines else text
        return title[:100]

    def _extract_error(self, text: str) -> str | None:
        """Extract error message from text."""
        # Look for common error patterns
        error_patterns = [
            r"(Error|Exception|Traceback):\s*(.+)",
            r"(500|502|503|504)\s+(.+)",
            r"failed?\s+(?:to|with)\s+(.+)",
        ]
        for pattern in error_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0)[:500]
        return None

    def _extract_endpoints(self, text: str) -> list[str]:
        """Extract API endpoints from text."""
        # Look for URL patterns
        url_pattern = r"(https?://[^\s]+|/[a-zA-Z0-9/_\-]+)"
        matches = re.findall(url_pattern, text)
        return list(set(matches))[:10]

    async def start(self) -> None:
        """Start the Slack monitor."""
        handler = AsyncSocketModeHandler(self.app, self.settings.slack.app_token)
        logger.info("Starting Slack monitor")
        await handler.start_async()

    async def stop(self) -> None:
        """Stop the Slack monitor."""
        logger.info("Stopping Slack monitor")
        await self.app.close()


class SlackReporter:
    """Reports workflow results back to Slack."""

    def __init__(self):
        self.settings = get_settings()
        self.app = AsyncApp(token=self.settings.slack.bot_token)

    async def post_investigation_started(self, channel_id: str, thread_ts: str, issue_id: UUID) -> None:
        """Post notification that investigation started."""
        try:
            await self.app.client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                text=f"🔍 *QA Agent Investigation Started*\nIssue ID: `{issue_id}`\nStatus: Investigating...",
            )
        except SlackApiError as e:
            logger.error("Failed to post investigation started", error=str(e))

    async def post_investigation_update(
        self, channel_id: str, thread_ts: str, issue_id: UUID, status: str, details: str
    ) -> None:
        """Post investigation progress update."""
        try:
            await self.app.client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                text=f"📋 *Investigation Update* (`{issue_id}`)\nStatus: {status}\n{details}",
            )
        except SlackApiError as e:
            logger.error("Failed to post investigation update", error=str(e))

    async def post_investigation_complete(
        self,
        channel_id: str,
        thread_ts: str,
        issue_id: UUID,
        summary: str,
        report_url: str,
        reproduced: bool,
        tests_generated: int,
    ) -> None:
        """Post investigation completion summary."""
        status_emoji = "✅" if reproduced else "❌"
        try:
            await self.app.client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                blocks=[
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": f"{status_emoji} QA Agent Investigation Complete",
                        },
                    },
                    {
                        "type": "section",
                        "fields": [
                            {"type": "mrkdwn", "text": f"*Issue ID:*\n`{issue_id}`"},
                            {"type": "mrkdwn", "text": f"*Reproduced:*\n{'Yes' if reproduced else 'No'}"},
                            {"type": "mrkdwn", "text": f"*Tests Generated:*\n{tests_generated}"},
                            {"type": "mrkdwn", "text": f"*Report:*\n<{report_url}|View Report>"},
                        ],
                    },
                    {
                        "type": "section",
                        "text": {"type": "mrkdwn", "text": f"*Summary:*\n{summary}"},
                    },
                ],
            )
        except SlackApiError as e:
            logger.error("Failed to post investigation complete", error=str(e))

    async def request_approval(
        self, channel_id: str, thread_ts: str, issue_id: UUID, details: str
    ) -> None:
        """Request human approval for an action."""
        try:
            await self.app.client.chat_postMessage(
                channel=channel_id,
                thread_ts=thread_ts,
                blocks=[
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": "⏸️ Human Approval Required",
                        },
                    },
                    {
                        "type": "section",
                        "text": {"type": "mrkdwn", "text": f"*Issue:* `{issue_id}`\n{details}"},
                    },
                    {
                        "type": "actions",
                        "elements": [
                            {
                                "type": "button",
                                "text": {"type": "plain_text", "text": "Approve"},
                                "style": "primary",
                                "action_id": f"approve_{issue_id}",
                                "value": str(issue_id),
                            },
                            {
                                "type": "button",
                                "text": {"type": "plain_text", "text": "Reject"},
                                "style": "danger",
                                "action_id": f"reject_{issue_id}",
                                "value": str(issue_id),
                            },
                        ],
                    },
                ],
            )
        except SlackApiError as e:
            logger.error("Failed to request approval", error=str(e))
