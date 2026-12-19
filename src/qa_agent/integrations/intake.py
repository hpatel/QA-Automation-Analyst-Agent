"""Issue intake and normalization service."""

from dataclasses import dataclass
from uuid import UUID

from qa_agent.integrations.pubsub import IssueMessage, get_pubsub_client
from qa_agent.shared.config import get_settings
from qa_agent.shared.database import get_session
from qa_agent.shared.logging import get_logger
from qa_agent.shared.repository import IssueRepository
from qa_agent.shared.schemas import (
    IssueCategory,
    IssueCreate,
    IssuePriority,
    IssueSeverity,
    IssueStatus,
)

logger = get_logger(__name__)


@dataclass
class IntakeResult:
    """Result of intake processing."""
    issue_id: UUID
    created: bool
    duplicate_of: UUID | None
    status: IssueStatus


class IssueIntakeService:
    """Service for processing and normalizing incoming issues."""

    def __init__(self):
        self.settings = get_settings()
        self.pubsub = get_pubsub_client()

    async def process_slack_message(self, message: IssueMessage) -> IntakeResult:
        """Process a Slack message into a normalized issue."""
        logger.info("Processing Slack message", source_ref=message.source_ref)

        async with get_session() as session:
            issue_repo = IssueRepository(session)

            # Check for duplicate
            existing = await issue_repo.get_by_source_ref(message.source, message.source_ref)
            if existing:
                logger.info("Duplicate issue detected", issue_id=str(existing.issue_id))
                return IntakeResult(
                    issue_id=existing.issue_id,
                    created=False,
                    duplicate_of=existing.issue_id,
                    status=existing.status,
                )

            # Classify the issue (simplified - would use LLM in production)
            category, severity, priority = self._classify_issue(message)

            # Create issue
            issue_create = IssueCreate(
                source=message.source,
                source_ref=message.source_ref,
                title=message.title,
                description=message.description,
                correlation_id=message.correlation_id,
                category=category,
                severity=severity,
                priority=priority,
                environment=message.environment,
                error_message=message.error_message,
                endpoints=message.endpoints,
                reproduction_info=message.reproduction_info,
                application_ids=message.application_ids,
                service_ids=message.service_ids,
            )

            issue = await issue_repo.create(issue_create)

            # Add initial lifecycle event
            await issue_repo.add_lifecycle_event(
                issue_id=issue.issue_id,
                from_state=None,
                to_state=IssueStatus.DETECTED,
                actor="intake_service",
                metadata={"source": message.source, "source_ref": message.source_ref},
            )

            await session.commit()

            logger.info("Issue created", issue_id=str(issue.issue_id))

            # Publish to queue for workflow processing
            await self.pubsub.publish_issue(message)

            return IntakeResult(
                issue_id=issue.issue_id,
                created=True,
                duplicate_of=None,
                status=IssueStatus.DETECTED,
            )

    def _classify_issue(self, message: IssueMessage) -> tuple[IssueCategory, IssueSeverity, IssuePriority]:
        """Classify issue based on message content."""
        text = (message.title + " " + (message.description or "")).lower()

        # Determine category
        category = IssueCategory.APPLICATION_DEFECT
        if any(kw in text for kw in ["api", "endpoint", "rest", "graphql", "500", "502", "503"]):
            category = IssueCategory.API_SERVICE_DEFECT
        elif any(kw in text for kw in ["slow", "latency", "timeout", "performance"]):
            category = IssueCategory.PERFORMANCE_ISSUE
        elif any(kw in text for kw in ["integration", "webhook", "third-party", "external"]):
            category = IssueCategory.INTEGRATION_ISSUE
        elif any(kw in text for kw in ["data", "corrupt", "inconsistent", "missing"]):
            category = IssueCategory.DATA_INTEGRITY_ISSUE
        elif any(kw in text for kw in ["config", "configuration", "setting", "env var"]):
            category = IssueCategory.CONFIGURATION_ISSUE
        elif any(kw in text for kw in ["environment", "staging", "prod", "deployment"]):
            category = IssueCategory.ENVIRONMENT_ISSUE

        # Determine severity
        severity = IssueSeverity.MEDIUM
        if any(kw in text for kw in ["critical", "outage", "down", "all users", "production"]):
            severity = IssueSeverity.CRITICAL
        elif any(kw in text for kw in ["high", "major", "blocking", "urgent"]):
            severity = IssueSeverity.HIGH
        elif any(kw in text for kw in ["low", "minor", "cosmetic", "typos"]):
            severity = IssueSeverity.LOW

        # Determine priority
        priority = IssuePriority.P2
        if severity == IssueSeverity.CRITICAL:
            priority = IssuePriority.P0
        elif severity == IssueSeverity.HIGH:
            priority = IssuePriority.P1
        elif severity == IssueSeverity.LOW:
            priority = IssuePriority.P3

        return category, severity, priority


class DeduplicationService:
    """Service for deduplicating issues."""

    def __init__(self):
        self.settings = get_settings()

    async def find_duplicates(
        self, title: str, description: str | None, application_ids: list[UUID]
    ) -> list[UUID]:
        """Find potential duplicate issues."""
        # TODO: Implement semantic similarity search using Pinecone
        # For now, return empty list
        return []

    async def merge_issues(self, primary_id: UUID, duplicate_id: UUID) -> bool:
        """Merge duplicate issue into primary."""
        async with get_session() as session:
            issue_repo = IssueRepository(session)

            primary = await issue_repo.get(primary_id)
            duplicate = await issue_repo.get(duplicate_id)

            if not primary or not duplicate:
                return False

            # Update duplicate status
            await issue_repo.update(duplicate_id, {
                "status": IssueStatus.DUPLICATE,
                "parent_issue_id": primary_id,
            })

            # Add lifecycle event
            await issue_repo.add_lifecycle_event(
                issue_id=duplicate_id,
                from_state=duplicate.status,
                to_state=IssueStatus.DUPLICATE,
                actor="deduplication_service",
                metadata={"merged_into": str(primary_id)},
            )

            await session.commit()
            return True
