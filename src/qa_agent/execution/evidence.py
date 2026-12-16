"""Evidence capture and storage for test executions."""

import shutil
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from google.cloud import storage

from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class EvidenceArtifact:
    """Represents a captured evidence artifact."""
    artifact_id: str
    execution_id: str
    artifact_type: str  # screenshot, log, trace, report, video
    local_path: str
    gcs_path: str | None = None
    size_bytes: int = 0
    mime_type: str = ""
    metadata: dict = field(default_factory=dict)
    captured_at: datetime = field(default_factory=datetime.utcnow)


class EvidenceCollector:
    """Collects and stores test execution evidence."""

    def __init__(self, execution_id: str, environment: str):
        self.execution_id = execution_id
        self.environment = environment
        self.settings = get_settings()
        self.artifacts: list[EvidenceArtifact] = []
        self._local_dir = Path(f"/tmp/evidence-{execution_id}")
        self._local_dir.mkdir(parents=True, exist_ok=True)

    def add_artifact(
        self,
        artifact_type: str,
        local_path: str,
        mime_type: str = "",
        metadata: dict | None = None,
    ) -> EvidenceArtifact:
        """Add an evidence artifact from local file."""
        path = Path(local_path)
        if not path.exists():
            logger.warning("Artifact file not found", path=local_path)
            return None

        artifact = EvidenceArtifact(
            artifact_id=str(uuid.uuid4()),
            execution_id=self.execution_id,
            artifact_type=artifact_type,
            local_path=str(path),
            size_bytes=path.stat().st_size,
            mime_type=mime_type or self._guess_mime_type(path),
            metadata=metadata or {},
        )

        self.artifacts.append(artifact)
        logger.info("Evidence artifact collected", artifact_id=artifact.artifact_id, type=artifact_type)
        return artifact

    def add_artifact_from_bytes(
        self,
        artifact_type: str,
        content: bytes,
        filename: str,
        mime_type: str = "",
        metadata: dict | None = None,
    ) -> EvidenceArtifact:
        """Add an evidence artifact from bytes."""
        local_path = self._local_dir / filename
        local_path.write_bytes(content)

        return self.add_artifact(artifact_type, str(local_path), mime_type, metadata)

    def _guess_mime_type(self, path: Path) -> str:
        """Guess MIME type from file extension."""
        suffix = path.suffix.lower()
        mime_map = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".json": "application/json",
            ".log": "text/plain",
            ".txt": "text/plain",
            ".html": "text/html",
            ".xml": "application/xml",
            ".zip": "application/zip",
            ".mp4": "video/mp4",
            ".webm": "video/webm",
        }
        return mime_map.get(suffix, "application/octet-stream")

    async def upload_to_gcs(self) -> list[EvidenceArtifact]:
        """Upload all artifacts to Google Cloud Storage."""
        if not self.settings.storage.bucket_test_results:
            logger.warning("No GCS bucket configured for test results")
            return self.artifacts

        try:
            client = storage.Client(project=self.settings.gcp_project_id)
            bucket = client.bucket(self.settings.storage.bucket_test_results)

            for artifact in self.artifacts:
                if artifact.gcs_path:
                    continue  # Already uploaded

                # Generate GCS path
                gcs_path = f"evidence/{self.environment}/{self.execution_id}/{artifact.artifact_type}/{artifact.artifact_id}_{Path(artifact.local_path).name}"

                blob = bucket.blob(gcs_path)
                blob.upload_from_filename(artifact.local_path)
                blob.content_type = artifact.mime_type

                # Set metadata
                blob.metadata = {
                    "execution_id": self.execution_id,
                    "artifact_type": artifact.artifact_type,
                    "captured_at": artifact.captured_at.isoformat(),
                    **artifact.metadata,
                }
                blob.patch()

                artifact.gcs_path = f"gs://{self.settings.storage.bucket_test_results}/{gcs_path}"
                logger.info("Artifact uploaded to GCS", artifact_id=artifact.artifact_id, gcs_path=artifact.gcs_path)

            return self.artifacts

        except Exception as e:
            logger.error("Failed to upload evidence to GCS", error=str(e))
            return self.artifacts

    def get_artifacts_by_type(self, artifact_type: str) -> list[EvidenceArtifact]:
        """Get artifacts filtered by type."""
        return [a for a in self.artifacts if a.artifact_type == artifact_type]

    def get_summary(self) -> dict:
        """Get summary of collected evidence."""
        return {
            "execution_id": self.execution_id,
            "total_artifacts": len(self.artifacts),
            "by_type": {
                t: len(self.get_artifacts_by_type(t))
                for t in {a.artifact_type for a in self.artifacts}
            },
            "total_size_bytes": sum(a.size_bytes for a in self.artifacts),
            "uploaded": sum(1 for a in self.artifacts if a.gcs_path),
        }

    def cleanup_local(self) -> None:
        """Clean up local evidence files."""
        if self._local_dir.exists():
            shutil.rmtree(self._local_dir)
            logger.info("Local evidence cleaned up", execution_id=self.execution_id)


async def capture_playwright_artifacts(
    execution_id: str,
    environment: str,
    screenshots_dir: str,
    traces_dir: str,
    videos_dir: str,
) -> EvidenceCollector:
    """Capture Playwright-specific artifacts."""
    collector = EvidenceCollector(execution_id, environment)

    # Screenshots
    screenshots_path = Path(screenshots_dir)
    if screenshots_path.exists():
        for screenshot in screenshots_path.rglob("*.png"):
            collector.add_artifact("screenshot", str(screenshot), "image/png")

    # Traces
    traces_path = Path(traces_dir)
    if traces_path.exists():
        for trace in traces_path.rglob("*.zip"):
            collector.add_artifact("trace", str(trace), "application/zip")

    # Videos
    videos_path = Path(videos_dir)
    if videos_path.exists():
        for video in videos_path.rglob("*.webm"):
            collector.add_artifact("video", str(video), "video/webm")

    return collector


async def capture_pytest_artifacts(
    execution_id: str,
    environment: str,
    report_path: str,
    logs: str = "",
) -> EvidenceCollector:
    """Capture pytest-specific artifacts."""
    collector = EvidenceCollector(execution_id, environment)

    # JSON report
    if report_path and Path(report_path).exists():
        collector.add_artifact("report", report_path, "application/json")

    # Logs
    if logs:
        log_path = collector._local_dir / "test_output.log"
        log_path.write_text(logs)
        collector.add_artifact("log", str(log_path), "text/plain")

    return collector
