"""Test execution framework for running tests and capturing evidence."""

import asyncio
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger
from qa_agent.shared.schemas import TestType

logger = get_logger(__name__)


@dataclass
class TestExecutionConfig:
    """Configuration for test execution."""
    test_type: TestType
    target_path: str  # Path to test file or directory
    environment: str
    environment_config: dict = field(default_factory=dict)
    timeout: int = 300
    parallel_workers: int = 4
    extra_args: list[str] = field(default_factory=list)
    env_vars: dict[str, str] = field(default_factory=dict)


@dataclass
class TestResult:
    """Result of a test execution."""
    execution_id: str
    test_type: TestType
    status: str  # passed, failed, error, skipped
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    duration_ms: int = 0
    output: str = ""
    error: str = ""
    evidence: dict = field(default_factory=dict)
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: datetime | None = None


class TestRunner:
    """Base test runner."""

    def __init__(self, config: TestExecutionConfig):
        self.config = config
        self.settings = get_settings()

    async def run(self) -> TestResult:
        """Run tests and return result."""
        raise NotImplementedError


class PytestRunner(TestRunner):
    """Runner for pytest-based tests (API, integration, database)."""

    async def run(self) -> TestResult:
        """Run pytest tests."""
        execution_id = str(uuid.uuid4())
        start_time = datetime.utcnow()

        # Build pytest command
        cmd = [
            "python", "-m", "pytest",
            self.config.target_path,
            "-v",
            "--tb=short",
            f"--timeout={self.config.timeout}",
            f"-n={self.config.parallel_workers}",
            "--json-report",
            f"--json-report-file=/tmp/pytest-report-{execution_id}.json",
            *self.config.extra_args,
        ]

        # Prepare environment
        env = os.environ.copy()
        env.update(self.config.env_vars)
        env.update(self.config.environment_config)

        logger.info(
            "Starting pytest execution",
            execution_id=execution_id,
            target=self.config.target_path,
            environment=self.config.environment,
        )

        try:
            # Run pytest
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
                cwd=self.settings.test_execution.playwright_browsers_path.replace("/ms-playwright", ""),
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.config.timeout,
            )

            duration_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)

            # Parse JSON report
            report_path = f"/tmp/pytest-report-{execution_id}.json"
            result_data = {}
            if os.path.exists(report_path):
                with open(report_path) as f:
                    result_data = json.load(f)

            # Extract counts
            summary = result_data.get("summary", {})
            total = summary.get("total", 0)
            passed = summary.get("passed", 0)
            failed = summary.get("failed", 0)
            skipped = summary.get("skipped", 0)

            # Determine overall status
            if process.returncode == 0:
                status = "passed"
            elif failed > 0:
                status = "failed"
            else:
                status = "error"

            # Collect evidence
            evidence = {
                "stdout": stdout.decode() if stdout else "",
                "stderr": stderr.decode() if stderr else "",
                "report_path": report_path,
                "json_report": result_data,
            }

            return TestResult(
                execution_id=execution_id,
                test_type=self.config.test_type,
                status=status,
                total_tests=total,
                passed=passed,
                failed=failed,
                skipped=skipped,
                duration_ms=duration_ms,
                output=stdout.decode() if stdout else "",
                error=stderr.decode() if stderr else "",
                evidence=evidence,
                completed_at=datetime.utcnow(),
            )

        except TimeoutError:
            return TestResult(
                execution_id=execution_id,
                test_type=self.config.test_type,
                status="error",
                error=f"Test execution timed out after {self.config.timeout}s",
                duration_ms=int((datetime.utcnow() - start_time).total_seconds() * 1000),
                completed_at=datetime.utcnow(),
            )
        except Exception as e:
            return TestResult(
                execution_id=execution_id,
                test_type=self.config.test_type,
                status="error",
                error=str(e),
                duration_ms=int((datetime.utcnow() - start_time).total_seconds() * 1000),
                completed_at=datetime.utcnow(),
            )


class PlaywrightRunner(TestRunner):
    """Runner for Playwright UI tests."""

    async def run(self) -> TestResult:
        """Run Playwright tests."""
        execution_id = str(uuid.uuid4())
        start_time = datetime.utcnow()

        # Build Playwright command
        cmd = [
            "python", "-m", "playwright", "test",
            self.config.target_path,
            f"--workers={self.config.parallel_workers}",
            f"--timeout={self.config.timeout * 1000}",
            "--reporter=json",
            f"--output=/tmp/playwright-report-{execution_id}.json",
            *self.config.extra_args,
        ]

        env = os.environ.copy()
        env.update(self.config.env_vars)
        env.update(self.config.environment_config)
        env["PLAYWRIGHT_BROWSERS_PATH"] = self.settings.test_execution.playwright_browsers_path

        logger.info(
            "Starting Playwright execution",
            execution_id=execution_id,
            target=self.config.target_path,
        )

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.config.timeout,
            )

            duration_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)

            # Parse JSON report
            report_path = f"/tmp/playwright-report-{execution_id}.json"
            result_data = {}
            if os.path.exists(report_path):
                with open(report_path) as f:
                    result_data = json.load(f)

            # Extract counts from Playwright report
            suites = result_data.get("suites", [])
            total = sum(len(s.get("specs", [])) for s in suites)
            passed = sum(
                1 for s in suites for spec in s.get("specs", [])
                if all(t.get("outcome") == "passed" for t in spec.get("tests", []))
            )
            failed = total - passed

            status = "passed" if process.returncode == 0 else "failed"

            evidence = {
                "stdout": stdout.decode() if stdout else "",
                "stderr": stderr.decode() if stderr else "",
                "report_path": report_path,
                "json_report": result_data,
                "screenshots_dir": f"/tmp/playwright-screenshots-{execution_id}",
                "traces_dir": f"/tmp/playwright-traces-{execution_id}",
            }

            return TestResult(
                execution_id=execution_id,
                test_type=self.config.test_type,
                status=status,
                total_tests=total,
                passed=passed,
                failed=failed,
                duration_ms=duration_ms,
                output=stdout.decode() if stdout else "",
                error=stderr.decode() if stderr else "",
                evidence=evidence,
                completed_at=datetime.utcnow(),
            )

        except TimeoutError:
            return TestResult(
                execution_id=execution_id,
                test_type=self.config.test_type,
                status="error",
                error=f"Test execution timed out after {self.config.timeout}s",
                duration_ms=int((datetime.utcnow() - start_time).total_seconds() * 1000),
                completed_at=datetime.utcnow(),
            )
        except Exception as e:
            return TestResult(
                execution_id=execution_id,
                test_type=self.config.test_type,
                status="error",
                error=str(e),
                duration_ms=int((datetime.utcnow() - start_time).total_seconds() * 1000),
                completed_at=datetime.utcnow(),
            )


class RequestsRunner(TestRunner):
    """Runner for simple HTTP API tests using requests."""

    async def run(self) -> TestResult:
        """Run requests-based API tests."""
        execution_id = str(uuid.uuid4())
        start_time = datetime.utcnow()

        # For requests tests, we run them as pytest tests
        # This runner is for simple standalone HTTP validation
        cmd = [
            "python", "-m", "pytest",
            self.config.target_path,
            "-v",
            "--tb=short",
            f"--timeout={self.config.timeout}",
            "--json-report",
            f"--json-report-file=/tmp/requests-report-{execution_id}.json",
            *self.config.extra_args,
        ]

        env = os.environ.copy()
        env.update(self.config.env_vars)
        env.update(self.config.environment_config)

        logger.info(
            "Starting Requests execution",
            execution_id=execution_id,
            target=self.config.target_path,
        )

        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )

            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.config.timeout,
            )

            duration_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)

            report_path = f"/tmp/requests-report-{execution_id}.json"
            result_data = {}
            if os.path.exists(report_path):
                with open(report_path) as f:
                    result_data = json.load(f)

            summary = result_data.get("summary", {})
            total = summary.get("total", 0)
            passed = summary.get("passed", 0)
            failed = summary.get("failed", 0)
            skipped = summary.get("skipped", 0)

            status = "passed" if process.returncode == 0 else "failed"

            evidence = {
                "stdout": stdout.decode() if stdout else "",
                "stderr": stderr.decode() if stderr else "",
                "report_path": report_path,
                "json_report": result_data,
            }

            return TestResult(
                execution_id=execution_id,
                test_type=self.config.test_type,
                status=status,
                total_tests=total,
                passed=passed,
                failed=failed,
                skipped=skipped,
                duration_ms=duration_ms,
                output=stdout.decode() if stdout else "",
                error=stderr.decode() if stderr else "",
                evidence=evidence,
                completed_at=datetime.utcnow(),
            )

        except TimeoutError:
            return TestResult(
                execution_id=execution_id,
                test_type=self.config.test_type,
                status="error",
                error=f"Test execution timed out after {self.config.timeout}s",
                duration_ms=int((datetime.utcnow() - start_time).total_seconds() * 1000),
                completed_at=datetime.utcnow(),
            )
        except Exception as e:
            return TestResult(
                execution_id=execution_id,
                test_type=self.config.test_type,
                status="error",
                error=str(e),
                duration_ms=int((datetime.utcnow() - start_time).total_seconds() * 1000),
                completed_at=datetime.utcnow(),
            )


def get_runner(config: TestExecutionConfig) -> TestRunner:
    """Factory function to get appropriate runner for test type."""
    runners = {
        TestType.API: PytestRunner,
        TestType.INTEGRATION: PytestRunner,
        TestType.DATABASE: PytestRunner,
        TestType.EVENT: PytestRunner,
        TestType.UI: PlaywrightRunner,
    }

    runner_class = runners.get(config.test_type, PytestRunner)
    return runner_class(config)


async def execute_tests(config: TestExecutionConfig) -> TestResult:
    """Execute tests with appropriate runner."""
    runner = get_runner(config)
    return await runner.run()
