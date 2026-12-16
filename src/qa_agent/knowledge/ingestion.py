"""Knowledge ingestion workers for incremental updates from external sources."""

import asyncio
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime

from qa_agent.knowledge.service import KnowledgeService, get_knowledge_service
from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class IngestionResult:
    """Result of an ingestion run."""
    source_type: str
    items_processed: int
    items_indexed: int
    items_skipped: int
    items_failed: int
    duration_seconds: float
    errors: list[str]


class BaseIngestionWorker:
    """Base class for knowledge ingestion workers."""

    def __init__(self, knowledge_service: KnowledgeService, source_type: str):
        self.knowledge_service = knowledge_service
        self.source_type = source_type
        self.settings = get_settings()
        self._last_run: datetime | None = None
        self._state_file = f"/tmp/ingestion_state_{source_type}.json"

    def _load_state(self) -> dict:
        """Load ingestion state from file."""
        if os.path.exists(self._state_file):
            with open(self._state_file) as f:
                return json.load(f)
        return {}

    def _save_state(self, state: dict) -> None:
        """Save ingestion state to file."""
        with open(self._state_file, "w") as f:
            json.dump(state, f, default=str)

    def _get_last_run(self) -> datetime | None:
        """Get last successful run timestamp."""
        state = self._load_state()
        last_run_str = state.get("last_run")
        if last_run_str:
            return datetime.fromisoformat(last_run_str)
        return None

    def _set_last_run(self, timestamp: datetime) -> None:
        """Update last successful run timestamp."""
        state = self._load_state()
        state["last_run"] = timestamp.isoformat()
        self._save_state(state)

    def _compute_content_hash(self, content: str) -> str:
        """Compute content hash for deduplication."""
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    async def run(self) -> IngestionResult:
        """Run the ingestion worker."""
        start_time = datetime.utcnow()
        last_run = self._get_last_run()

        logger.info(
            "Starting ingestion",
            source_type=self.source_type,
            last_run=last_run.isoformat() if last_run else "never",
        )

        result = IngestionResult(
            source_type=self.source_type,
            items_processed=0,
            items_indexed=0,
            items_skipped=0,
            items_failed=0,
            duration_seconds=0,
            errors=[],
        )

        try:
            items = await self._fetch_items(since=last_run)
            result.items_processed = len(items)

            for item in items:
                try:
                    # Check if already indexed with same content
                    if await self._is_duplicate(item):
                        result.items_skipped += 1
                        continue

                    success = await self._index_item(item)
                    if success:
                        result.items_indexed += 1
                    else:
                        result.items_failed += 1
                        result.errors.append(f"Failed to index {item.get('id', 'unknown')}")

                except Exception as e:
                    result.items_failed += 1
                    result.errors.append(f"Error processing {item.get('id', 'unknown')}: {str(e)}")
                    logger.error(
                        "Error processing item",
                        source_type=self.source_type,
                        item_id=item.get("id"),
                        error=str(e),
                    )

            self._set_last_run(datetime.utcnow())

        except Exception as e:
            result.errors.append(f"Worker error: {str(e)}")
            logger.error("Ingestion worker failed", source_type=self.source_type, error=str(e))

        result.duration_seconds = (datetime.utcnow() - start_time).total_seconds()

        logger.info(
            "Ingestion completed",
            source_type=self.source_type,
            processed=result.items_processed,
            indexed=result.items_indexed,
            skipped=result.items_skipped,
            failed=result.items_failed,
            duration=result.duration_seconds,
        )

        return result

    async def _fetch_items(self, since: datetime | None) -> list[dict]:
        """Fetch items from source since last run. Override in subclass."""
        raise NotImplementedError

    async def _is_duplicate(self, item: dict) -> bool:
        """Check if item with same content hash already exists. Override in subclass."""
        return False

    async def _index_item(self, item: dict) -> bool:
        """Index a single item. Override in subclass."""
        raise NotImplementedError


class ConfluenceIngestionWorker(BaseIngestionWorker):
    """Ingestion worker for Confluence pages."""

    def __init__(self, knowledge_service: KnowledgeService):
        super().__init__(knowledge_service, "confluence")

    async def _fetch_items(self, since: datetime | None) -> list[dict]:
        """Fetch Confluence pages updated since last run."""
        # Placeholder - would use Confluence API
        # Example: GET /rest/api/content?expand=body.storage,version&cql=lastmodified > {since}
        return []

    async def _is_duplicate(self, item: dict) -> bool:
        """Check if page with same content hash exists."""
        # Would query Pinecone for existing record with same content_hash
        return False

    async def _index_item(self, item: dict) -> bool:
        """Index a Confluence page."""
        result = await self.knowledge_service.index_confluence_page(
            page_id=item["id"],
            title=item["title"],
            content=item["content"],
            space_key=item["space_key"],
            labels=item.get("labels", []),
            application_ids=item.get("application_ids"),
            service_ids=item.get("service_ids"),
        )
        return result.success


class GitHubIngestionWorker(BaseIngestionWorker):
    """Ingestion worker for GitHub commits and PRs."""

    def __init__(self, knowledge_service: KnowledgeService):
        super().__init__(knowledge_service, "github")

    async def _fetch_items(self, since: datetime | None) -> list[dict]:
        """Fetch GitHub commits/PRs since last run."""
        # Placeholder - would use GitHub API
        # Example: GET /repos/{owner}/{repo}/commits?since={since}
        return []

    async def _is_duplicate(self, item: dict) -> bool:
        """Check if commit with same SHA exists."""
        return False

    async def _index_item(self, item: dict) -> bool:
        """Index a GitHub commit."""
        result = await self.knowledge_service.index_github_commit(
            commit_sha=item["sha"],
            message=item["message"],
            repo=item["repo"],
            author=item["author"],
            files_changed=item.get("files_changed", []),
            application_ids=item.get("application_ids"),
            service_ids=item.get("service_ids"),
        )
        return result.success


class SlackIngestionWorker(BaseIngestionWorker):
    """Ingestion worker for Slack threads."""

    def __init__(self, knowledge_service: KnowledgeService):
        super().__init__(knowledge_service, "slack")

    async def _fetch_items(self, since: datetime | None) -> list[dict]:
        """Fetch Slack threads since last run."""
        # Placeholder - would use Slack API
        return []

    async def _is_duplicate(self, item: dict) -> bool:
        """Check if thread with same channel/ts exists."""
        return False

    async def _index_item(self, item: dict) -> bool:
        """Index a Slack thread."""
        result = await self.knowledge_service.index_slack_thread(
            channel_id=item["channel_id"],
            thread_ts=item["thread_ts"],
            messages=item["messages"],
            application_ids=item.get("application_ids"),
            service_ids=item.get("service_ids"),
        )
        return result.success


class GCPIngestionWorker(BaseIngestionWorker):
    """Ingestion worker for GCP log entries."""

    def __init__(self, knowledge_service: KnowledgeService):
        super().__init__(knowledge_service, "gcp_logs")

    async def _fetch_items(self, since: datetime | None) -> list[dict]:
        """Fetch GCP log entries since last run."""
        # Placeholder - would use Cloud Logging API
        return []

    async def _is_duplicate(self, item: dict) -> bool:
        """Check if log entry with same ID exists."""
        return False

    async def _index_item(self, item: dict) -> bool:
        """Index a GCP log entry."""
        result = await self.knowledge_service.index_gcp_log_entry(
            log_id=item["log_id"],
            severity=item["severity"],
            message=item["message"],
            resource_labels=item.get("resource_labels"),
            application_ids=item.get("application_ids"),
            service_ids=item.get("service_ids"),
        )
        return result.success


class ArchitectureIngestionWorker(BaseIngestionWorker):
    """Ingestion worker for architecture documents."""

    def __init__(self, knowledge_service: KnowledgeService):
        super().__init__(knowledge_service, "architecture")

    async def _fetch_items(self, since: datetime | None) -> list[dict]:
        """Fetch architecture documents since last run."""
        # Placeholder - would scan document repository
        return []

    async def _is_duplicate(self, item: dict) -> bool:
        """Check if document with same content hash exists."""
        return False

    async def _index_item(self, item: dict) -> bool:
        """Index an architecture document."""
        result = await self.knowledge_service.index_architecture_doc(
            doc_id=item["doc_id"],
            title=item["title"],
            content=item["content"],
            doc_type=item["doc_type"],
            application_ids=item.get("application_ids"),
            service_ids=item.get("service_ids"),
        )
        return result.success


class IngestionOrchestrator:
    """Orchestrates all ingestion workers."""

    def __init__(self, knowledge_service: KnowledgeService):
        self.knowledge_service = knowledge_service
        self.workers = {
            "confluence": ConfluenceIngestionWorker(knowledge_service),
            "github": GitHubIngestionWorker(knowledge_service),
            "slack": SlackIngestionWorker(knowledge_service),
            "gcp_logs": GCPIngestionWorker(knowledge_service),
            "architecture": ArchitectureIngestionWorker(knowledge_service),
        }

    async def run_all(self) -> dict[str, IngestionResult]:
        """Run all ingestion workers."""
        results = {}
        for name, worker in self.workers.items():
            logger.info("Running ingestion worker", worker=name)
            results[name] = await worker.run()
        return results

    async def run_scheduled(self, interval_hours: int = 24) -> None:
        """Run ingestion workers on a schedule."""
        while True:
            logger.info("Starting scheduled ingestion run")
            await self.run_all()
            logger.info("Scheduled ingestion run completed, sleeping", hours=interval_hours)
            await asyncio.sleep(interval_hours * 3600)


# Global orchestrator instance
_ingestion_orchestrator: IngestionOrchestrator | None = None


def get_ingestion_orchestrator() -> IngestionOrchestrator:
    """Get the global ingestion orchestrator instance."""
    global _ingestion_orchestrator
    if _ingestion_orchestrator is None:
        _ingestion_orchestrator = IngestionOrchestrator(get_knowledge_service())
    return _ingestion_orchestrator
