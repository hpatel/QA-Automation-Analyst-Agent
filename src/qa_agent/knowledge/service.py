"""Knowledge management service for semantic retrieval and indexing."""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from qa_agent.knowledge.pinecone_client import (
    KnowledgeRecord,
    SearchResult,
    get_pinecone_client,
)
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class IndexingResult:
    """Result of indexing operation."""
    success: bool
    record_id: str
    source_type: str
    error: str = ""


class KnowledgeService:
    """Service for managing knowledge base with semantic search."""

    def __init__(self):
        self.client = get_pinecone_client()

    async def initialize(self) -> None:
        """Initialize the knowledge base."""
        await self.client.initialize_index()

    async def index_jira_ticket(
        self,
        ticket_id: str,
        title: str,
        description: str,
        status: str,
        project_key: str,
        issue_type: str,
        assignee: str = "",
        labels: list[str] = None,
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
    ) -> IndexingResult:
        """Index a Jira ticket."""
        content = f"{title}\n\n{description}"
        content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]

        record = KnowledgeRecord(
            id=f"jira-{ticket_id}",
            source_type="jira",
            source_id=ticket_id,
            title=title,
            content=content,
            summary=description[:500] if description else "",
            application_ids=[str(a) for a in (application_ids or [])],
            service_ids=[str(s) for s in (service_ids or [])],
            tags=["jira", project_key.lower(), issue_type.lower(), status.lower()] + (labels or []),
            metadata={
                "project_key": project_key,
                "issue_type": issue_type,
                "status": status,
                "assignee": assignee,
            },
            content_hash=content_hash,
        )

        success = await self.client.upsert_record(record)
        return IndexingResult(
            success=success,
            record_id=record.id,
            source_type="jira",
            error="" if success else "Failed to upsert",
        )

    async def index_confluence_page(
        self,
        page_id: str,
        title: str,
        content: str,
        space_key: str,
        labels: list[str] = None,
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
    ) -> IndexingResult:
        """Index a Confluence page."""
        content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]

        record = KnowledgeRecord(
            id=f"confluence-{page_id}",
            source_type="confluence",
            source_id=page_id,
            title=title,
            content=content,
            summary=content[:500] if content else "",
            application_ids=[str(a) for a in (application_ids or [])],
            service_ids=[str(s) for s in (service_ids or [])],
            tags=["confluence", space_key.lower()] + (labels or []),
            metadata={
                "space_key": space_key,
            },
            content_hash=content_hash,
        )

        success = await self.client.upsert_record(record)
        return IndexingResult(
            success=success,
            record_id=record.id,
            source_type="confluence",
            error="" if success else "Failed to upsert",
        )

    async def index_github_commit(
        self,
        commit_sha: str,
        message: str,
        repo: str,
        author: str,
        files_changed: list[str] = None,
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
    ) -> IndexingResult:
        """Index a GitHub commit."""
        content = f"Commit: {message}\n\nFiles changed:\n" + "\n".join(files_changed or [])
        content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]

        record = KnowledgeRecord(
            id=f"github-commit-{commit_sha}",
            source_type="github",
            source_id=commit_sha,
            title=f"Commit: {message[:100]}",
            content=content,
            summary=message[:500],
            application_ids=[str(a) for a in (application_ids or [])],
            service_ids=[str(s) for s in (service_ids or [])],
            tags=["github", "commit", repo] + (files_changed or [])[:10],
            metadata={
                "repo": repo,
                "author": author,
                "files_changed": files_changed or [],
            },
            content_hash=content_hash,
        )

        success = await self.client.upsert_record(record)
        return IndexingResult(
            success=success,
            record_id=record.id,
            source_type="github",
            error="" if success else "Failed to upsert",
        )

    async def index_slack_thread(
        self,
        channel_id: str,
        thread_ts: str,
        messages: list[dict],
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
    ) -> IndexingResult:
        """Index a Slack thread."""
        content = "\n".join([
            f"{m.get('user', 'unknown')}: {m.get('text', '')}"
            for m in messages
        ])
        content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]

        record = KnowledgeRecord(
            id=f"slack-{channel_id}-{thread_ts}",
            source_type="slack",
            source_id=f"{channel_id}/{thread_ts}",
            title=f"Slack thread in {channel_id}",
            content=content,
            summary=content[:500],
            application_ids=[str(a) for a in (application_ids or [])],
            service_ids=[str(s) for s in (service_ids or [])],
            tags=["slack", channel_id],
            metadata={
                "channel_id": channel_id,
                "thread_ts": thread_ts,
                "message_count": len(messages),
            },
            content_hash=content_hash,
        )

        success = await self.client.upsert_record(record)
        return IndexingResult(
            success=success,
            record_id=record.id,
            source_type="slack",
            error="" if success else "Failed to upsert",
        )

    async def index_gcp_log_entry(
        self,
        log_id: str,
        severity: str,
        message: str,
        resource_labels: dict = None,
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
    ) -> IndexingResult:
        """Index a GCP log entry."""
        content = f"Severity: {severity}\n\n{message}"
        content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]

        record = KnowledgeRecord(
            id=f"gcp-log-{log_id}",
            source_type="gcp_logs",
            source_id=log_id,
            title=f"Log: {severity} - {message[:100]}",
            content=content,
            summary=message[:500],
            application_ids=[str(a) for a in (application_ids or [])],
            service_ids=[str(s) for s in (service_ids or [])],
            tags=["gcp_logs", severity.lower()],
            metadata={
                "severity": severity,
                "resource_labels": resource_labels or {},
            },
            content_hash=content_hash,
        )

        success = await self.client.upsert_record(record)
        return IndexingResult(
            success=success,
            record_id=record.id,
            source_type="gcp_logs",
            error="" if success else "Failed to upsert",
        )

    async def index_architecture_doc(
        self,
        doc_id: str,
        title: str,
        content: str,
        doc_type: str,  # architecture, design, runbook, troubleshooting
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
    ) -> IndexingResult:
        """Index an architecture document."""
        content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]

        record = KnowledgeRecord(
            id=f"arch-{doc_id}",
            source_type="architecture",
            source_id=doc_id,
            title=title,
            content=content,
            summary=content[:500],
            application_ids=[str(a) for a in (application_ids or [])],
            service_ids=[str(s) for s in (service_ids or [])],
            tags=["architecture", doc_type],
            metadata={
                "doc_type": doc_type,
            },
            content_hash=content_hash,
        )

        success = await self.client.upsert_record(record)
        return IndexingResult(
            success=success,
            record_id=record.id,
            source_type="architecture",
            error="" if success else "Failed to upsert",
        )

    async def search(
        self,
        query: str,
        top_k: int = 10,
        source_types: list[str] = None,
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
        tags: list[str] = None,
    ) -> list[SearchResult]:
        """Search knowledge base with filters."""
        filter_dict = {}

        if source_types:
            filter_dict["source_type"] = {"$in": source_types}

        if application_ids:
            filter_dict["application_ids"] = {"$in": [str(a) for a in application_ids]}

        if service_ids:
            filter_dict["service_ids"] = {"$in": [str(s) for s in service_ids]}

        if tags:
            filter_dict["tags"] = {"$in": tags}

        return await self.client.search(
            query=query,
            top_k=top_k,
            filter_dict=filter_dict if filter_dict else None,
        )

    async def search_for_issue(
        self,
        issue_title: str,
        issue_description: str,
        error_message: str = "",
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
    ) -> dict[str, list[SearchResult]]:
        """Search for relevant knowledge for an issue."""
        # Build search queries
        queries = [
            issue_title,
            issue_description,
            error_message,
            f"{issue_title} {error_message}",
        ]

        results = {}
        for query in queries:
            if not query.strip():
                continue
            search_results = await self.search(
                query=query,
                top_k=5,
                application_ids=application_ids,
                service_ids=service_ids,
            )
            results[query] = search_results

        return results

    async def get_stats(self) -> dict:
        """Get knowledge base statistics."""
        return await self.client.get_index_stats()

    async def invalidate_stale_knowledge(
        self,
        validity_end: datetime,
        source_types: list[str] = None,
    ) -> int:
        """Mark stale knowledge as expired (soft delete by updating validity_end)."""
        # This would require a more complex implementation
        # For now, return 0
        return 0


# Global service instance
_knowledge_service: KnowledgeService | None = None


def get_knowledge_service() -> KnowledgeService:
    """Get the global knowledge service instance."""
    global _knowledge_service
    if _knowledge_service is None:
        _knowledge_service = KnowledgeService()
    return _knowledge_service
