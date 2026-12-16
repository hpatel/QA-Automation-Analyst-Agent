"""Shared environment concurrency control with PostgreSQL-backed locking."""

import asyncio
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta

import asyncpg

from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LockResult:
    """Result of a lock operation."""
    acquired: bool
    lock_id: str | None = None
    message: str = ""
    expires_at: datetime | None = None


@dataclass
class ResourceLock:
    """Represents a resource lock."""
    lock_id: str
    resource_type: str
    resource_id: str
    owner_id: str
    acquired_at: datetime
    expires_at: datetime
    metadata: dict = None


class EnvironmentLockManager:
    """Manages locks for shared environment resources using PostgreSQL."""

    def __init__(self):
        self.settings = get_settings()
        self._pool: asyncpg.Pool | None = None

    async def _get_pool(self) -> asyncpg.Pool:
        """Get or create connection pool."""
        if self._pool is None:
            self._pool = await asyncpg.create_pool(
                self.settings.database.url.replace("postgresql+asyncpg://", "postgresql://"),
                min_size=2,
                max_size=10,
            )
        return self._pool

    async def initialize(self) -> None:
        """Initialize lock tables."""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS environment_locks (
                    lock_id UUID PRIMARY KEY,
                    resource_type VARCHAR(50) NOT NULL,
                    resource_id VARCHAR(255) NOT NULL,
                    owner_id VARCHAR(255) NOT NULL,
                    acquired_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    expires_at TIMESTAMPTZ NOT NULL,
                    metadata JSONB DEFAULT '{}',
                    UNIQUE(resource_type, resource_id)
                );

                CREATE INDEX IF NOT EXISTS idx_environment_locks_expires
                ON environment_locks(expires_at);

                CREATE INDEX IF NOT EXISTS idx_environment_locks_owner
                ON environment_locks(owner_id);
            """)

    @asynccontextmanager
    async def acquire_lock(
        self,
        resource_type: str,
        resource_id: str,
        owner_id: str,
        ttl_seconds: int = 300,
        metadata: dict | None = None,
        timeout_seconds: int = 30,
    ):
        """
        Acquire a lock on a shared resource.

        Args:
            resource_type: Type of resource (e.g., 'database', 'test_account', 'queue')
            resource_id: Unique identifier for the resource
            owner_id: Unique identifier for the lock owner (workflow/execution ID)
            ttl_seconds: Time-to-live for the lock in seconds
            metadata: Optional metadata to store with the lock
            timeout_seconds: Maximum time to wait for lock acquisition

        Yields:
            LockResult with acquisition status
        """
        lock_id = str(uuid.uuid4())
        acquired = False
        lock_result = LockResult(acquired=False, message="Timeout waiting for lock")

        pool = await self._get_pool()
        start_time = datetime.utcnow()

        while (datetime.utcnow() - start_time).total_seconds() < timeout_seconds:
            try:
                async with pool.acquire() as conn:
                    # Try to insert lock (will fail if already exists)
                    result = await conn.execute("""
                        INSERT INTO environment_locks
                        (lock_id, resource_type, resource_id, owner_id, acquired_at, expires_at, metadata)
                        VALUES ($1, $2, $3, $4, NOW(), NOW() + $5::interval, $6)
                        ON CONFLICT (resource_type, resource_id) DO NOTHING
                        RETURNING lock_id
                    """, lock_id, resource_type, resource_id, owner_id,
                        f"{ttl_seconds} seconds", metadata or {})

                    if "INSERT" in result:
                        acquired = True
                        expires_at = datetime.utcnow() + timedelta(seconds=ttl_seconds)
                        lock_result = LockResult(
                            acquired=True,
                            lock_id=lock_id,
                            message="Lock acquired",
                            expires_at=expires_at,
                        )
                        logger.info(
                            "Lock acquired",
                            lock_id=lock_id,
                            resource_type=resource_type,
                            resource_id=resource_id,
                            owner_id=owner_id,
                        )
                        break

                    # Lock exists, check if expired
                    existing = await conn.fetchrow("""
                        SELECT lock_id, owner_id, expires_at
                        FROM environment_locks
                        WHERE resource_type = $1 AND resource_id = $2
                    """, resource_type, resource_id)

                    if existing and existing["expires_at"] < datetime.utcnow():
                        # Expired - try to take over
                        result = await conn.execute("""
                            UPDATE environment_locks
                            SET lock_id = $1, owner_id = $2, acquired_at = NOW(),
                                expires_at = NOW() + $3::interval, metadata = $4
                            WHERE resource_type = $5 AND resource_id = $6
                            AND expires_at < NOW()
                        """, lock_id, owner_id, f"{ttl_seconds} seconds",
                            metadata or {}, resource_type, resource_id)

                        if "UPDATE" in result:
                            acquired = True
                            expires_at = datetime.utcnow() + timedelta(seconds=ttl_seconds)
                            lock_result = LockResult(
                                acquired=True,
                                lock_id=lock_id,
                                message="Lock acquired (stolen expired)",
                                expires_at=expires_at,
                            )
                            logger.info(
                                "Lock acquired (stolen expired)",
                                lock_id=lock_id,
                                resource_type=resource_type,
                                resource_id=resource_id,
                                owner_id=owner_id,
                            )
                            break

                if not acquired:
                    await asyncio.sleep(1)  # Wait before retry

            except Exception as e:
                logger.error("Error acquiring lock", error=str(e))
                await asyncio.sleep(1)

        if not acquired:
            lock_result = LockResult(
                acquired=False,
                message=f"Timeout waiting for lock after {timeout_seconds}s",
            )
            logger.warning(
                "Lock acquisition timeout",
                resource_type=resource_type,
                resource_id=resource_id,
                owner_id=owner_id,
            )

        try:
            yield lock_result
        finally:
            if acquired:
                await self.release_lock(lock_id, owner_id)

    async def release_lock(self, lock_id: str, owner_id: str) -> bool:
        """Release a lock owned by the specified owner."""
        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                result = await conn.execute("""
                    DELETE FROM environment_locks
                    WHERE lock_id = $1 AND owner_id = $2
                """, lock_id, owner_id)

                if "DELETE" in result:
                    logger.info("Lock released", lock_id=lock_id, owner_id=owner_id)
                    return True
                else:
                    logger.warning("Lock release failed - not owner or not found",
                                 lock_id=lock_id, owner_id=owner_id)
                    return False
        except Exception as e:
            logger.error("Error releasing lock", lock_id=lock_id, error=str(e))
            return False

    async def extend_lock(self, lock_id: str, owner_id: str, additional_seconds: int) -> bool:
        """Extend lock TTL."""
        try:
            pool = await self._get_pool()
            async with pool.acquire() as conn:
                result = await conn.execute("""
                    UPDATE environment_locks
                    SET expires_at = expires_at + $1::interval
                    WHERE lock_id = $2 AND owner_id = $3
                """, f"{additional_seconds} seconds", lock_id, owner_id)

                return "UPDATE" in result
        except Exception as e:
            logger.error("Error extending lock", lock_id=lock_id, error=str(e))
            return False

    async def get_lock_info(self, resource_type: str, resource_id: str) -> dict | None:
        """Get information about a lock."""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT lock_id, resource_type, resource_id, owner_id,
                       acquired_at, expires_at, metadata
                FROM environment_locks
                WHERE resource_type = $1 AND resource_id = $2
            """, resource_type, resource_id)

            if row:
                return dict(row)
            return None

    async def cleanup_expired_locks(self) -> int:
        """Remove expired locks. Returns count of removed locks."""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            result = await conn.execute("""
                DELETE FROM environment_locks
                WHERE expires_at < NOW()
            """)
            # Extract count from result like "DELETE 5"
            count = int(result.split()[-1]) if "DELETE" in result else 0
            if count > 0:
                logger.info("Cleaned up expired locks", count=count)
            return count

    async def get_locks_by_owner(self, owner_id: str) -> list[dict]:
        """Get all locks held by an owner."""
        pool = await self._get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch("""
                SELECT lock_id, resource_type, resource_id, owner_id,
                       acquired_at, expires_at, metadata
                FROM environment_locks
                WHERE owner_id = $1
            """, owner_id)
            return [dict(row) for row in rows]

    async def close(self) -> None:
        """Close the connection pool."""
        if self._pool:
            await self._pool.close()
            self._pool = None


# Global lock manager instance
_lock_manager: EnvironmentLockManager | None = None


def get_lock_manager() -> EnvironmentLockManager:
    """Get the global lock manager instance."""
    global _lock_manager
    if _lock_manager is None:
        _lock_manager = EnvironmentLockManager()
    return _lock_manager
