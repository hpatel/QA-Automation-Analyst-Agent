"""Environment readiness validation for QA environments."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

import asyncpg
import httpx

from qa_agent.registry.models import Environment
from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ReadinessCheck:
    """Result of a single readiness check."""
    name: str
    passed: bool
    message: str
    details: dict = field(default_factory=dict)
    duration_ms: int = 0


@dataclass
class ReadinessResult:
    """Overall readiness validation result."""
    environment_id: UUID
    environment_name: str
    overall_passed: bool
    checks: list[ReadinessCheck]
    started_at: datetime
    completed_at: datetime
    duration_ms: int


class EnvironmentReadinessValidator:
    """Validates environment readiness before test execution."""

    def __init__(self):
        self.settings = get_settings()

    async def validate(self, environment: Environment) -> ReadinessResult:
        """Run all readiness checks for an environment."""
        started_at = datetime.utcnow()
        checks = []

        logger.info("Starting environment readiness validation", environment_id=str(environment.environment_id), environment_name=environment.name)

        # Run all checks
        checks.append(await self._check_service_health(environment))
        checks.append(await self._check_database_connectivity(environment))
        checks.append(await self._check_messaging_connectivity(environment))
        checks.append(await self._check_credentials(environment))
        checks.append(await self._check_test_fixtures(environment))
        checks.append(await self._check_version_compatibility(environment))

        overall_passed = all(c.passed for c in checks)
        completed_at = datetime.utcnow()
        duration_ms = int((completed_at - started_at).total_seconds() * 1000)

        result = ReadinessResult(
            environment_id=environment.environment_id,
            environment_name=environment.name,
            overall_passed=overall_passed,
            checks=checks,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
        )

        logger.info(
            "Environment readiness validation completed",
            environment_id=str(environment.environment_id),
            overall_passed=overall_passed,
            duration_ms=duration_ms,
        )

        return result

    async def _check_service_health(self, environment: Environment) -> ReadinessCheck:
        """Check service health endpoints."""
        start = datetime.utcnow()
        health_checks = environment.health_checks or {}

        if not health_checks:
            return ReadinessCheck(
                name="service_health",
                passed=False,
                message="No health checks configured",
                duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
            )

        passed = True
        details = {}

        async with httpx.AsyncClient(timeout=10.0) as client:
            for service_name, health_path in health_checks.items():
                try:
                    # Construct URL from environment config
                    base_url = environment.config_references.get("base_url", "")
                    if not base_url:
                        details[service_name] = {"error": "No base URL configured"}
                        passed = False
                        continue

                    url = f"{base_url.rstrip('/')}/{health_path.lstrip('/')}"
                    response = await client.get(url)

                    if response.status_code == 200:
                        details[service_name] = {"status": "healthy", "status_code": response.status_code}
                    else:
                        details[service_name] = {"status": "unhealthy", "status_code": response.status_code}
                        passed = False

                except Exception as e:
                    details[service_name] = {"error": str(e)}
                    passed = False

        return ReadinessCheck(
            name="service_health",
            passed=passed,
            message="All services healthy" if passed else "Some services unhealthy",
            details=details,
            duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
        )

    async def _check_database_connectivity(self, environment: Environment) -> ReadinessCheck:
        """Check database connectivity."""
        start = datetime.utcnow()
        db_deps = environment.database_dependencies or {}

        if not db_deps:
            return ReadinessCheck(
                name="database_connectivity",
                passed=True,
                message="No database dependencies configured",
                duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
            )

        passed = True
        details = {}

        for db_name, db_config in db_deps.items():
            try:
                host = db_config.get("host")
                port = db_config.get("port", 5432)
                database = db_config.get("database")
                user = db_config.get("user")
                password = db_config.get("password")

                if not all([host, database, user, password]):
                    details[db_name] = {"error": "Incomplete database configuration"}
                    passed = False
                    continue

                conn = await asyncpg.connect(
                    host=host,
                    port=port,
                    database=database,
                    user=user,
                    password=password,
                    timeout=10,
                )
                await conn.execute("SELECT 1")
                await conn.close()
                details[db_name] = {"status": "connected"}

            except Exception as e:
                details[db_name] = {"error": str(e)}
                passed = False

        return ReadinessCheck(
            name="database_connectivity",
            passed=passed,
            message="All databases connected" if passed else "Some databases unreachable",
            details=details,
            duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
        )

    async def _check_messaging_connectivity(self, environment: Environment) -> ReadinessCheck:
        """Check messaging system connectivity."""
        start = datetime.utcnow()
        msg_deps = environment.messaging_dependencies or {}

        if not msg_deps:
            return ReadinessCheck(
                name="messaging_connectivity",
                passed=True,
                message="No messaging dependencies configured",
                duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
            )

        # Placeholder - would check Pub/Sub, Kafka, etc.
        return ReadinessCheck(
            name="messaging_connectivity",
            passed=True,
            message="Messaging connectivity check not fully implemented",
            details={"note": "Placeholder implementation"},
            duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
        )

    async def _check_credentials(self, environment: Environment) -> ReadinessCheck:
        """Check test credentials and permissions."""
        start = datetime.utcnow()
        creds = environment.credentials_refs or {}

        if not creds:
            return ReadinessCheck(
                name="credentials",
                passed=False,
                message="No credentials configured",
                duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
            )

        # Placeholder - would validate credentials with Secret Manager
        return ReadinessCheck(
            name="credentials",
            passed=True,
            message="Credentials check not fully implemented",
            details={"credentials_found": list(creds.keys())},
            duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
        )

    async def _check_test_fixtures(self, environment: Environment) -> ReadinessCheck:
        """Check test fixtures availability."""
        start = datetime.utcnow()
        fixtures = environment.test_fixtures or {}

        return ReadinessCheck(
            name="test_fixtures",
            passed=True,
            message="Test fixtures check not fully implemented",
            details={"fixtures_found": list(fixtures.keys())},
            duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
        )

    async def _check_version_compatibility(self, environment: Environment) -> ReadinessCheck:
        """Check application/service version compatibility."""
        start = datetime.utcnow()
        app_versions = environment.application_versions or {}
        svc_versions = environment.service_versions or {}

        # Placeholder - would compare with issue requirements
        return ReadinessCheck(
            name="version_compatibility",
            passed=True,
            message="Version compatibility check not fully implemented",
            details={
                "application_versions": app_versions,
                "service_versions": svc_versions,
            },
            duration_ms=int((datetime.utcnow() - start).total_seconds() * 1000),
        )
