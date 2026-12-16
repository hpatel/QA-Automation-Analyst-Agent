"""Integration tests for test execution framework."""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from qa_agent.execution.runner import (
    TestExecutionConfig,
    TestResult,
    PytestRunner,
    PlaywrightRunner,
    RequestsRunner,
    get_runner,
    execute_tests,
)
from qa_agent.execution.evidence import (
    EvidenceCollector,
    EvidenceArtifact,
    capture_playwright_artifacts,
    capture_pytest_artifacts,
)
from qa_agent.shared.schemas import TestType


class TestTestExecutionConfig:
    """Tests for TestExecutionConfig."""

    def test_config_creation(self):
        """Test creating execution config."""
        config = TestExecutionConfig(
            test_type=TestType.API,
            target_path="tests/api",
            environment="staging",
            timeout=300,
        )
        
        assert config.test_type == TestType.API
        assert config.target_path == "tests/api"
        assert config.environment == "staging"
        assert config.timeout == 300


class TestPytestRunner:
    """Tests for PytestRunner."""

    @pytest.mark.asyncio
    async def test_runner_creation(self):
        """Test creating pytest runner."""
        config = TestExecutionConfig(
            test_type=TestType.API,
            target_path="tests/api",
            environment="staging",
        )
        
        runner = PytestRunner(config)
        assert runner.config == config

    @pytest.mark.asyncio
    async def test_get_runner_factory(self):
        """Test runner factory returns correct runner."""
        config = TestExecutionConfig(
            test_type=TestType.API,
            target_path="tests/api",
            environment="staging",
        )
        
        runner = get_runner(config)
        assert isinstance(runner, PytestRunner)
        
        # Test UI runner
        config_ui = TestExecutionConfig(
            test_type=TestType.UI,
            target_path="tests/ui",
            environment="staging",
        )
        runner_ui = get_runner(config_ui)
        assert isinstance(runner_ui, PlaywrightRunner)


class TestPlaywrightRunner:
    """Tests for PlaywrightRunner."""

    @pytest.mark.asyncio
    async def test_runner_creation(self):
        """Test creating playwright runner."""
        config = TestExecutionConfig(
            test_type=TestType.UI,
            target_path="tests/ui",
            environment="staging",
        )
        
        runner = PlaywrightRunner(config)
        assert runner.config == config


class TestRequestsRunner:
    """Tests for RequestsRunner."""

    @pytest.mark.asyncio
    async def test_runner_creation(self):
        """Test creating requests runner."""
        config = TestExecutionConfig(
            test_type=TestType.API,
            target_path="tests/api",
            environment="staging",
        )
        
        runner = RequestsRunner(config)
        assert runner.config == config


class TestEvidenceCollector:
    """Tests for EvidenceCollector."""

    @pytest.mark.asyncio
    async def test_collector_creation(self):
        """Test creating evidence collector."""
        execution_id = str(uuid4())
        collector = EvidenceCollector(execution_id, "staging")
        
        assert collector.execution_id == execution_id
        assert collector.environment == "staging"
        assert len(collector.artifacts) == 0

    @pytest.mark.asyncio
    async def test_add_artifact_from_bytes(self):
        """Test adding artifact from bytes."""
        execution_id = str(uuid4())
        collector = EvidenceCollector(execution_id, "staging")
        
        artifact = collector.add_artifact_from_bytes(
            artifact_type="log",
            content=b"test log content",
            filename="test.log",
            mime_type="text/plain",
        )
        
        assert artifact is not None
        assert artifact.artifact_type == "log"
        assert artifact.size_bytes == len(b"test log content")
        assert artifact.mime_type == "text/plain"
        assert len(collector.artifacts) == 1

    @pytest.mark.asyncio
    async def test_get_artifacts_by_type(self):
        """Test filtering artifacts by type."""
        execution_id = str(uuid4())
        collector = EvidenceCollector(execution_id, "staging")
        
        collector.add_artifact_from_bytes("log", b"log1", "log1.log")
        collector.add_artifact_from_bytes("screenshot", b"img1", "img1.png", "image/png")
        collector.add_artifact_from_bytes("log", b"log2", "log2.log")
        
        logs = collector.get_artifacts_by_type("log")
        screenshots = collector.get_artifacts_by_type("screenshot")
        
        assert len(logs) == 2
        assert len(screenshots) == 1

    @pytest.mark.asyncio
    async def test_get_summary(self):
        """Test getting evidence summary."""
        execution_id = str(uuid4())
        collector = EvidenceCollector(execution_id, "staging")
        
        collector.add_artifact_from_bytes("log", b"log1", "log1.log")
        collector.add_artifact_from_bytes("screenshot", b"img1", "img1.png", "image/png")
        
        summary = collector.get_summary()
        
        assert summary["execution_id"] == execution_id
        assert summary["total_artifacts"] == 2
        assert summary["by_type"]["log"] == 1
        assert summary["by_type"]["screenshot"] == 1
        assert summary["total_size_bytes"] > 0


class TestCaptureFunctions:
    """Tests for capture helper functions."""

    @pytest.mark.asyncio
    async def test_capture_pytest_artifacts(self):
        """Test capturing pytest artifacts."""
        execution_id = str(uuid4())
        
        collector = await capture_pytest_artifacts(
            execution_id=execution_id,
            environment="staging",
            report_path="/nonexistent/report.json",
            logs="test output logs",
        )
        
        assert collector.execution_id == execution_id
        assert len(collector.artifacts) == 1  # Only logs artifact since report doesn't exist
        assert collector.artifacts[0].artifact_type == "log"