"""Knowledge lifecycle management for invalidation, revalidation, and archival."""

import asyncio
import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from qa_agent.knowledge.pinecone_client import (
    PineconeClient,
    get_pinecone_client,
)
from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LifecycleResult:
    """Result of a lifecycle operation."""
    operation: str
    records_affected: int
    duration_seconds: float
    errors: list[str]


class KnowledgeLifecycleManager:
    """Manages knowledge lifecycle: invalidation, revalidation, archival."""

    def __init__(self, client: PineconeClient | None = None):
        self.client = client or get_pinecone_client()
        self.settings = get_settings()

    async def invalidate_by_source(
        self,
        source_type: str,
        source_id: str,
        reason: str = "source_updated",
    ) -> LifecycleResult:
        """Invalidate knowledge records from a specific source."""
        start_time = datetime.utcnow()
        errors = []

        try:
            # Find records by source
            filter_dict = {
                "source_type": source_type,
                "source_id": source_id,
            }

            # Query to find matching records
            results = self.client.index.query(
                vector=[0.0] * 768,  # Dummy vector
                top_k=10000,
                filter=filter_dict,
                namespace=self.client.settings.pinecone.namespace,
                include_metadata=True,
            )

            records_updated = 0
            for match in results.matches:
                try:
                    # Update validity_end to now (soft delete)
                    metadata = match.metadata or {}
                    metadata["validity_end"] = datetime.utcnow().isoformat()
                    metadata["invalidation_reason"] = reason
                    metadata["invalidated_at"] = datetime.utcnow().isoformat()

                    self.client.index.update(
                        id=match.id,
                        metadata=metadata,
                        namespace=self.client.settings.pinecone.namespace,
                    )
                    records_updated += 1

                except Exception as e:
                    errors.append(f"Failed to invalidate {match.id}: {str(e)}")

            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(
                "Invalidated records by source",
                source_type=source_type,
                source_id=source_id,
                records_updated=records_updated,
            )

            return LifecycleResult(
                operation="invalidate_by_source",
                records_affected=records_updated,
                duration_seconds=duration,
                errors=errors,
            )

        except Exception as e:
            errors.append(str(e))
            return LifecycleResult(
                operation="invalidate_by_source",
                records_affected=0,
                duration_seconds=(datetime.utcnow() - start_time).total_seconds(),
                errors=[str(e)],
            )

    async def invalidate_by_application(
        self,
        application_id: UUID,
        reason: str = "application_updated",
    ) -> LifecycleResult:
        """Invalidate all knowledge for an application."""
        start_time = datetime.utcnow()
        errors = []

        try:
            filter_dict = {
                "application_ids": {"$in": [str(application_id)]},
            }

            results = self.client.index.query(
                vector=[0.0] * 768,
                top_k=10000,
                filter=filter_dict,
                namespace=self.client.settings.pinecone.namespace,
                include_metadata=True,
            )

            records_updated = 0
            for match in results.matches:
                try:
                    metadata = match.metadata or {}
                    metadata["validity_end"] = datetime.utcnow().isoformat()
                    metadata["invalidation_reason"] = reason
                    metadata["invalidated_at"] = datetime.utcnow().isoformat()

                    self.client.index.update(
                        id=match.id,
                        metadata=metadata,
                        namespace=self.client.settings.pinecone.namespace,
                    )
                    records_updated += 1

                except Exception as e:
                    errors.append(f"Failed to invalidate {match.id}: {str(e)}")

            (datetime.utcnow() - start_time).total_seconds()
            logger.info(
                "Invalidated records by application",
                application_id=str(application_id),
                records_updated=records_updated,
            )

            return LifecycleResult(
                operation="invalidate_by_application",
                records_affected=records_updated,
                duration_seconds=(datetime.utcnow() - start_time).total_seconds(),
                errors=errors,
            )

        except Exception as e:
            return LifecycleResult(
                operation="invalidate_by_application",
                records_affected=0,
                duration_seconds=(datetime.utcnow() - start_time).total_seconds(),
                errors=[str(e)],
            )

    async def revalidate_record(
        self,
        record_id: str,
        new_content: str,
        new_metadata: dict | None = None,
    ) -> bool:
        """Revalidate and update a knowledge record with new content."""
        try:
            # Generate new embedding
            embedding = await self.client._generate_embedding(new_content)
            content_hash = hashlib.sha256(new_content.encode()).hexdigest()[:16]

            metadata = {
                "content_hash": content_hash,
                "revalidated_at": datetime.utcnow().isoformat(),
                "revalidation_count": 1,  # Would increment existing count
            }
            if new_metadata:
                metadata.update(new_metadata)

            self.client.index.update(
                id=record_id,
                values=embedding,
                metadata=new_metadata or {},
                namespace=self.client.settings.pinecone.namespace,
            )

            logger.info("Record revalidated", record_id=record_id)
            return True

        except Exception as e:
            logger.error("Failed to revalidate record", record_id=record_id, error=str(e))
            return False

    async def archive_expired_records(
        self,
        validity_end: datetime,
        source_types: list[str] = None,
        dry_run: bool = True,
    ) -> dict:
        """Archive (soft delete) records past their validity end date."""
        start_time = datetime.utcnow()
        errors = []
        archived = 0

        try:
            filter_dict = {
                "validity_end": {"$lt": validity_end.isoformat()},
            }
            if source_types:
                filter_dict["source_type"] = {"$in": source_types}

            results = self.client.index.query(
                vector=[0.0] * 768,
                top_k=10000,
                filter=filter_dict,
                namespace=self.client.settings.pinecone.namespace,
                include_metadata=True,
            )

            for match in results.matches:
                try:
                    if not dry_run:
                        metadata = match.metadata or {}
                        metadata["archived"] = True
                        metadata["archived_at"] = datetime.utcnow().isoformat()
                        metadata["archive_reason"] = "expired_validity"

                        self.client.index.update(
                            id=match.id,
                            metadata=metadata,
                            namespace=self.client.settings.pinecone.namespace,
                        )
                    archived += 1

                except Exception as e:
                    errors.append(f"Failed to archive {match.id}: {str(e)}")

            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(
                "Archived expired records",
                archived=archived,
                dry_run=dry_run,
                duration=duration,
            )

            return {
                "archived": archived,
                "dry_run": dry_run,
                "duration_seconds": duration,
                "errors": errors,
            }

        except Exception as e:
            return {
                "archived": 0,
                "dry_run": dry_run,
                "duration_seconds": (datetime.utcnow() - start_time).total_seconds(),
                "errors": [str(e)],
            }

    async def weekly_stale_validation(
        self,
        max_age_days: int = 30,
        source_types: list[str] = None,
    ) -> dict:
        """Weekly validation of stale knowledge records."""
        start_time = datetime.utcnow()
        cutoff = datetime.utcnow() - timedelta(days=max_age_days)
        errors = []
        flagged = 0

        try:
            filter_dict = {
                "updated_at": {"$lt": cutoff.isoformat()},
            }
            if source_types:
                filter_dict["source_type"] = {"$in": source_types}

            results = self.client.index.query(
                vector=[0.0] * 768,
                top_k=10000,
                filter=filter_dict,
                namespace=self.client.settings.pinecone.namespace,
                include_metadata=True,
            )

            flagged_records = []
            for match in results.matches:
                metadata = match.metadata or {}
                # Flag for review
                flagged_records.append({
                    "id": match.id,
                    "source_type": metadata.get("source_type"),
                    "source_id": metadata.get("source_id"),
                    "title": metadata.get("title"),
                    "last_updated": metadata.get("updated_at"),
                    "age_days": (datetime.utcnow() - datetime.fromisoformat(metadata.get("updated_at", datetime.utcnow().isoformat()))).days,
                })
                flagged += 1

            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(
                "Weekly stale validation completed",
                flagged=flagged,
                duration=duration,
            )

            return {
                "flagged_count": flagged,
                "flagged_records": flagged_records,
                "duration_seconds": duration,
                "errors": errors,
            }

        except Exception as e:
            return {
                "flagged_count": 0,
                "flagged_records": [],
                "duration_seconds": (datetime.utcnow() - start_time).total_seconds(),
                "errors": [str(e)],
            }

    async def run_maintenance_cycle(
        self,
        max_age_days: int = 30,
        archive_expired: bool = True,
        dry_run: bool = True,
    ) -> dict:
        """Run a full maintenance cycle."""
        start_time = datetime.utcnow()
        results = {}

        # Weekly stale validation
        results["stale_validation"] = await self.weekly_stale_validation()

        # Archive expired records
        if archive_expired:
            results["archive_expired"] = await self.archive_expired_records(
                validity_end=datetime.utcnow(),
                dry_run=dry_run,
            )

        duration = (datetime.utcnow() - start_time).total_seconds()
        results["total_duration_seconds"] = duration

        logger.info("Maintenance cycle completed", duration=duration)
        return results


class KnowledgeLifecycleScheduler:
    """Schedules periodic lifecycle maintenance tasks."""

    def __init__(self, lifecycle_manager: KnowledgeLifecycleManager):
        self.lifecycle_manager = lifecycle_manager
        self._running = False

    async def run_weekly_maintenance(
        self,
        max_age_days: int = 30,
        archive_expired: bool = True,
        dry_run: bool = True,
    ) -> None:
        """Run weekly maintenance cycle."""
        logger.info("Starting weekly maintenance")
        results = await self.lifecycle_manager.run_maintenance_cycle(
            max_age_days=max_age_days,
            archive_expired=archive_expired,
            dry_run=dry_run,
        )
        logger.info("Weekly maintenance completed", results=results)

    async def run_scheduled(
        self,
        interval_hours: int = 168,  # Weekly
        max_age_days: int = 30,
        archive_expired: bool = True,
        dry_run: bool = True,
    ) -> None:
        """Run maintenance on a schedule."""
        while True:
            logger.info("Running scheduled maintenance")
            await self.run_weekly_maintenance(
                max_age_days=max_age_days,
                archive_expired=archive_expired,
                dry_run=dry_run,
            )
            logger.info("Scheduled maintenance completed, sleeping", hours=interval_hours)
            await asyncio.sleep(interval_hours * 3600)


# Global instances
_lifecycle_manager: KnowledgeLifecycleManager | None = None
_lifecycle_scheduler: KnowledgeLifecycleScheduler | None = None


def get_lifecycle_manager() -> KnowledgeLifecycleManager:
    """Get the global lifecycle manager instance."""
    global _lifecycle_manager
    if _lifecycle_manager is None:
        _lifecycle_manager = KnowledgeLifecycleManager()
    return _lifecycle_manager


def get_lifecycle_scheduler() -> KnowledgeLifecycleScheduler:
    """Get the global lifecycle scheduler instance."""
    global _lifecycle_scheduler
    if _lifecycle_scheduler is None:
        _lifecycle_scheduler = KnowledgeLifecycleScheduler(get_lifecycle_manager())
    return _lifecycle_scheduler
