"""Pinecone client for semantic knowledge retrieval."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime

from pinecone import Pinecone, ServerlessSpec

from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class KnowledgeRecord:
    """A knowledge record for storage in Pinecone."""
    id: str
    source_type: str  # jira, confluence, github, slack, gcp_logs, architecture
    source_id: str
    title: str
    content: str
    summary: str = ""
    application_ids: list[str] = field(default_factory=list)
    service_ids: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    validity_start: datetime | None = None
    validity_end: datetime | None = None
    content_hash: str = ""


@dataclass
class SearchResult:
    """Result from a semantic search."""
    record: KnowledgeRecord
    score: float
    matched_fields: list[str] = field(default_factory=list)


class PineconeClient:
    """Client for interacting with Pinecone vector database."""

    def __init__(self, settings=None):
        self._settings = settings or get_settings()
        self._client: Pinecone | None = None
        self._index = None

    @property
    def settings(self):
        return self._settings

    @property
    def client(self) -> Pinecone:
        """Get or create Pinecone client."""
        if self._client is None:
            self._client = Pinecone(api_key=self._settings.pinecone.api_key)
        return self._client

    @property
    def index(self):
        """Get or create index reference."""
        if self._index is None:
            self._index = self.client.Index(
                self._settings.pinecone.index_name,
                host=self._settings.pinecone.host if hasattr(self._settings.pinecone, 'host') else None
            )
        return self._index

    async def initialize_index(self, dimension: int = 768, metric: str = "cosine") -> None:
        """Create index if it doesn't exist."""
        try:
            # Check if index exists
            indexes = self.client.list_indexes()
            index_names = [idx.name for idx in indexes]

            if self.settings.pinecone.index_name not in index_names:
                logger.info("Creating Pinecone index", name=self.settings.pinecone.index_name)

                # Create serverless index
                self.client.create_index(
                    name=self.settings.pinecone.index_name,
                    dimension=dimension,
                    metric=metric,
                    spec=ServerlessSpec(
                        cloud="aws",  # or "gcp" depending on your setup
                        region=self.settings.pinecone.environment.replace("-gcp", "").replace("-aws", "")
                    )
                )

                # Wait for index to be ready
                await self._wait_for_index_ready()

            logger.info("Pinecone index ready", name=self.settings.pinecone.index_name)

        except Exception as e:
            logger.error("Failed to initialize Pinecone index", error=str(e))
            raise

    async def _wait_for_index_ready(self, timeout: int = 60) -> None:
        """Wait for index to be ready."""
        import time
        start = time.time()
        while time.time() - start < timeout:
            try:
                desc = self.client.describe_index(self.settings.pinecone.index_name)
                if desc.status.ready:
                    return
            except Exception:
                pass
            await asyncio.sleep(2)
        raise TimeoutError("Index not ready within timeout")

    async def upsert_record(self, record: KnowledgeRecord) -> bool:
        """Upsert a knowledge record."""
        try:
            # Generate embedding for the content
            embedding = await self._generate_embedding(record.content)

            # Prepare metadata
            metadata = {
                "source_type": record.source_type,
                "source_id": record.source_id,
                "title": record.title,
                "summary": record.summary[:1000] if record.summary else "",
                "application_ids": record.application_ids,
                "service_ids": record.service_ids,
                "tags": record.tags,
                "created_at": record.created_at.isoformat(),
                "updated_at": record.updated_at.isoformat(),
                "validity_start": record.validity_start.isoformat() if record.validity_start else "",
                "validity_end": record.validity_end.isoformat() if record.validity_end else "",
                "content_hash": record.content_hash,
                **record.metadata,
            }

            # Upsert to Pinecone
            self.index.upsert(
                vectors=[{
                    "id": record.id,
                    "values": embedding,
                    "metadata": metadata,
                }],
                namespace=self.settings.pinecone.namespace,
            )

            logger.info("Record upserted", record_id=record.id, source_type=record.source_type)
            return True

        except Exception as e:
            logger.error("Failed to upsert record", record_id=record.id, error=str(e))
            return False

    async def upsert_batch(self, records: list[KnowledgeRecord]) -> int:
        """Upsert multiple records in batch."""
        if not records:
            return 0

        try:
            vectors = []
            for record in records:
                embedding = await self._generate_embedding(record.content)
                metadata = {
                    "source_type": record.source_type,
                    "source_id": record.source_id,
                    "title": record.title,
                    "summary": record.summary[:1000] if record.summary else "",
                    "application_ids": record.application_ids,
                    "service_ids": record.service_ids,
                    "tags": record.tags,
                    "created_at": record.created_at.isoformat(),
                    "updated_at": record.updated_at.isoformat(),
                    "validity_start": record.validity_start.isoformat() if record.validity_start else "",
                    "validity_end": record.validity_end.isoformat() if record.validity_end else "",
                    "content_hash": record.content_hash,
                    **record.metadata,
                }
                vectors.append({
                    "id": record.id,
                    "values": embedding,
                    "metadata": metadata,
                })

            # Batch upsert (Pinecone handles batching internally)
            self.index.upsert(
                vectors=vectors,
                namespace=self.settings.pinecone.namespace,
            )

            logger.info("Batch upserted", count=len(records))
            return len(records)

        except Exception as e:
            logger.error("Failed to upsert batch", error=str(e))
            return 0

    async def search(
        self,
        query: str,
        top_k: int = 10,
        filter_dict: dict | None = None,
        namespace: str | None = None,
    ) -> list[SearchResult]:
        """Semantic search for knowledge records."""
        try:
            # Generate query embedding
            query_embedding = await self._generate_embedding(query)

            # Build filter
            pinecone_filter = {}
            if filter_dict:
                for key, value in filter_dict.items():
                    if isinstance(value, list):
                        pinecone_filter[key] = {"$in": value}
                    else:
                        pinecone_filter[key] = value

            # Search
            results = self.index.query(
                vector=query_embedding,
                top_k=top_k,
                filter=pinecone_filter if pinecone_filter else None,
                namespace=namespace or self.settings.pinecone.namespace,
                include_metadata=True,
                include_values=False,
            )

            # Convert to SearchResult objects
            search_results = []
            for match in results.matches:
                metadata = match.metadata or {}
                record = KnowledgeRecord(
                    id=match.id,
                    source_type=metadata.get("source_type", ""),
                    source_id=metadata.get("source_id", ""),
                    title=metadata.get("title", ""),
                    content="",  # Content not stored in metadata
                    summary=metadata.get("summary", ""),
                    application_ids=metadata.get("application_ids", []),
                    service_ids=metadata.get("service_ids", []),
                    tags=metadata.get("tags", []),
                    created_at=datetime.fromisoformat(metadata["created_at"]) if metadata.get("created_at") else datetime.utcnow(),
                    updated_at=datetime.fromisoformat(metadata["updated_at"]) if metadata.get("updated_at") else datetime.utcnow(),
                    validity_start=datetime.fromisoformat(metadata["validity_start"]) if metadata.get("validity_start") else None,
                    validity_end=datetime.fromisoformat(metadata["validity_end"]) if metadata.get("validity_end") else None,
                    content_hash=metadata.get("content_hash", ""),
                    metadata={k: v for k, v in metadata.items() if k not in [
                        "source_type", "source_id", "title", "summary",
                        "application_ids", "service_ids", "tags",
                        "created_at", "updated_at", "validity_start",
                        "validity_end", "content_hash",
                    ]},
                )
                search_results.append(SearchResult(
                    record=record,
                    score=match.score,
                ))

            return search_results

        except Exception as e:
            logger.error("Search failed", query=query, error=str(e))
            return []

    async def delete_record(self, record_id: str) -> bool:
        """Delete a record by ID."""
        try:
            self.index.delete(
                ids=[record_id],
                namespace=self.settings.pinecone.namespace,
            )
            logger.info("Record deleted", record_id=record_id)
            return True
        except Exception as e:
            logger.error("Failed to delete record", record_id=record_id, error=str(e))
            return False

    async def delete_by_filter(self, filter_dict: dict) -> int:
        """Delete records matching filter."""
        try:
            # Pinecone doesn't support delete by filter directly
            # Would need to query first, then delete by IDs
            results = self.index.query(
                vector=[0.0] * 768,  # Dummy vector
                top_k=10000,
                filter=filter_dict,
                namespace=self.settings.pinecone.namespace,
                include_metadata=False,
            )

            ids = [match.id for match in results.matches]
            if ids:
                self.index.delete(ids=ids, namespace=self.settings.pinecone.namespace)
                logger.info("Records deleted by filter", count=len(ids))

            return len(ids)
        except Exception as e:
            logger.error("Failed to delete by filter", error=str(e))
            return 0

    async def _generate_embedding(self, text: str) -> list[float]:
        """Generate embedding for text using Google Gemini."""
        # Placeholder - would use actual embedding model
        # For now, return a deterministic hash-based embedding
        import hashlib
        hash_obj = hashlib.sha256(text.encode())
        hash_bytes = hash_obj.digest()

        # Convert to 768-dim vector (repeat hash)
        embedding = []
        for i in range(768):
            embedding.append((hash_bytes[i % 32] / 255.0) * 2 - 1)

        return embedding

    async def get_index_stats(self) -> dict:
        """Get index statistics."""
        try:
            stats = self.index.describe_index_stats()
            return {
                "total_vectors": stats.total_vector_count,
                "dimension": stats.dimension,
                "index_fullness": stats.index_fullness,
                "namespaces": dict(stats.namespaces) if stats.namespaces else {},
            }
        except Exception as e:
            logger.error("Failed to get index stats", error=str(e))
            return {}


# Global client instance
_pinecone_client: PineconeClient | None = None


def get_pinecone_client(settings=None) -> PineconeClient:
    """Get the global Pinecone client instance."""
    global _pinecone_client
    if _pinecone_client is None:
        _pinecone_client = PineconeClient(settings)
    return _pinecone_client
