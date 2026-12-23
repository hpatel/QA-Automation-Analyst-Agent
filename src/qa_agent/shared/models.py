"""SQLAlchemy models for shared domain entities (issues, workflows, executions)."""

from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import (
    ARRAY,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY as PG_ARRAY
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from qa_agent.shared.database import Base


class Issue(Base):
    """Issue model - core entity for tracked issues."""

    __tablename__ = "issues"

    issue_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    priority: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="DETECTED")
    application_ids: Mapped[list[UUID]] = mapped_column(
        PG_ARRAY(PG_UUID(as_uuid=True)), nullable=False, default=list
    )
    service_ids: Mapped[list[UUID]] = mapped_column(
        PG_ARRAY(PG_UUID(as_uuid=True)), nullable=False, default=list
    )
    environment: Mapped[str | None] = mapped_column(String(50))
    error_message: Mapped[str | None] = mapped_column(Text)
    endpoints: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    reproduction_info: Mapped[str | None] = mapped_column(Text)
    workflow_id: Mapped[str | None] = mapped_column(String(255))
    correlation_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), nullable=False, default=uuid4
    )
    parent_issue_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("issues.issue_id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    parent_issue: Mapped[Optional["Issue"]] = relationship(
        "Issue", remote_side=[issue_id], backref="child_issues"
    )
    lifecycle_events: Mapped[list["IssueLifecycle"]] = relationship(
        "IssueLifecycle", back_populates="issue", cascade="all, delete-orphan"
    )
    test_executions: Mapped[list["TestExecution"]] = relationship(
        "TestExecution", back_populates="issue", cascade="all, delete-orphan"
    )
    generated_tests: Mapped[list["GeneratedTest"]] = relationship(
        "GeneratedTest", back_populates="issue", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("source", "source_ref", name="uq_issues_source_ref"),
        Index("idx_issues_status", "status"),
        Index("idx_issues_correlation", "correlation_id"),
        Index("idx_issues_application", "application_ids", postgresql_using="gin"),
        Index("idx_issues_service", "service_ids", postgresql_using="gin"),
        Index("idx_issues_workflow", "workflow_id"),
    )

    def __repr__(self) -> str:
        return f"<Issue(id={self.issue_id}, title={self.title[:50]}, status={self.status})>"


class IssueLifecycle(Base):
    """Issue lifecycle history model."""

    __tablename__ = "issue_lifecycle"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    issue_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("issues.issue_id", ondelete="CASCADE"),
        nullable=False,
    )
    from_state: Mapped[str | None] = mapped_column(String(30))
    to_state: Mapped[str] = mapped_column(String(30), nullable=False)
    actor: Mapped[str] = mapped_column(String(100), nullable=False)
    event_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    issue: Mapped["Issue"] = relationship("Issue", back_populates="lifecycle_events")

    __table_args__ = (
        Index("idx_issue_lifecycle_issue", "issue_id"),
    )

    def __repr__(self) -> str:
        return f"<IssueLifecycle(issue={self.issue_id}, {self.from_state} -> {self.to_state})>"


class TestExecution(Base):
    """Test execution model."""

    __tablename__ = "test_executions"

    execution_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    issue_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("issues.issue_id", ondelete="CASCADE"),
        nullable=False,
    )
    workflow_id: Mapped[str | None] = mapped_column(String(255))
    test_type: Mapped[str] = mapped_column(String(30), nullable=False)
    target_service_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("services.service_id", ondelete="SET NULL"),
    )
    environment: Mapped[str] = mapped_column(String(50), nullable=False)
    test_selection_criteria: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    results: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    evidence: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )

    # Relationships
    issue: Mapped["Issue"] = relationship("Issue", back_populates="test_executions")
    generated_tests: Mapped[list["GeneratedTest"]] = relationship(
        "GeneratedTest", back_populates="execution"
    )

    __table_args__ = (
        Index("idx_test_executions_issue", "issue_id"),
        Index("idx_test_executions_workflow", "workflow_id"),
    )

    def __repr__(self) -> str:
        return f"<TestExecution(id={self.execution_id}, issue={self.issue_id}, type={self.test_type})>"


class GeneratedTest(Base):
    """Generated test model."""

    __tablename__ = "generated_tests"

    test_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    issue_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("issues.issue_id", ondelete="CASCADE"),
        nullable=False,
    )
    execution_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("test_executions.execution_id", ondelete="SET NULL"),
    )
    service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("services.service_id", ondelete="CASCADE"),
        nullable=False,
    )
    test_type: Mapped[str] = mapped_column(String(30), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    test_code: Mapped[str] = mapped_column(Text, nullable=False)
    detects_defect: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    validation_status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    pr_url: Mapped[str | None] = mapped_column(String(500))
    pr_status: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Relationships
    issue: Mapped["Issue"] = relationship("Issue", back_populates="generated_tests")
    execution: Mapped[Optional["TestExecution"]] = relationship(
        "TestExecution", back_populates="generated_tests"
    )

    __table_args__ = (
        Index("idx_generated_tests_issue", "issue_id"),
    )

    def __repr__(self) -> str:
        return f"<GeneratedTest(id={self.test_id}, file={self.file_path}, status={self.validation_status})>"


class FlakyTestStat(Base):
    """Flaky test statistics model."""

    __tablename__ = "flaky_test_stats"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    test_file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    test_function: Mapped[str] = mapped_column(String(200), nullable=False)
    service_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("services.service_id", ondelete="SET NULL"),
    )
    total_runs: Mapped[int] = mapped_column(nullable=False, default=0)
    failed_runs: Mapped[int] = mapped_column(nullable=False, default=0)
    flake_rate: Mapped[float] = mapped_column(nullable=False, default=0.0)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    __table_args__ = (
        UniqueConstraint(
            "test_file_path", "test_function", "service_id", name="uq_flaky_test_stats_unique"
        ),
    )

    def __repr__(self) -> str:
        return f"<FlakyTestStat(file={self.test_file_path}, func={self.test_function}, rate={self.flake_rate})>"
