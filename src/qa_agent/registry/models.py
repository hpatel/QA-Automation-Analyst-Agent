"""SQLAlchemy models for Application and Service Registry."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    ARRAY,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from qa_agent.shared.database import Base


class Application(Base):
    """Application registry model."""

    __tablename__ = "applications"

    application_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    business_owner: Mapped[str | None] = mapped_column(String(100))
    technical_owner: Mapped[str | None] = mapped_column(String(100))
    slack_channels: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    github_repos: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    confluence_spaces: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    tech_stack: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    environments: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    test_suites: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    services: Mapped[list["Service"]] = relationship(
        "Service", back_populates="application", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Application(id={self.application_id}, name={self.name})>"


class Service(Base):
    """Service registry model."""

    __tablename__ = "services"

    service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    application_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("applications.application_id", ondelete="CASCADE"),
        nullable=False,
    )
    api_endpoints: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    repository: Mapped[str | None] = mapped_column(String(500))
    runtime: Mapped[str | None] = mapped_column(String(100))
    database_dependencies: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    cache_dependencies: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    messaging_dependencies: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    external_integrations: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    ownership: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    application: Mapped["Application"] = relationship(
        "Application", back_populates="services"
    )
    source_dependencies: Mapped[list["Dependency"]] = relationship(
        "Dependency",
        foreign_keys="Dependency.source_id",
        primaryjoin="and_(Dependency.source_type=='service', Dependency.source_id==Service.service_id)",
    )
    target_dependencies: Mapped[list["Dependency"]] = relationship(
        "Dependency",
        foreign_keys="Dependency.target_id",
        primaryjoin="and_(Dependency.target_type=='service', Dependency.target_id==Service.service_id)",
    )

    __table_args__ = (
        UniqueConstraint("application_id", "name", name="uq_services_app_name"),
        Index("idx_services_application", "application_id"),
    )

    def __repr__(self) -> str:
        return f"<Service(id={self.service_id}, name={self.name}, app_id={self.application_id})>"


class Dependency(Base):
    """Dependency relationship model."""

    __tablename__ = "dependencies"

    dependency_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    target_type: Mapped[str] = mapped_column(String(30), nullable=False)
    target_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    relationship: Mapped[str | None] = mapped_column(String(200))
    criticality: Mapped[str] = mapped_column(
        String(20), nullable=False, default="medium"
    )
    version: Mapped[str | None] = mapped_column(String(50))
    environments: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships for service-to-service dependencies (commented out due to SQLAlchemy 2.0 typing issues)
    # source_service = relationship(
    #     "Service",
    #     primaryjoin="and_(Dependency.source_type=='service', Dependency.source_id==Service.service_id)",
    #     back_populates="source_dependencies",
    #     viewonly=True,
    # )
    # target_service = relationship(
    #     "Service",
    #     primaryjoin="and_(Dependency.target_type=='service', Dependency.target_id==Service.service_id)",
    #     back_populates="target_dependencies",
    #     viewonly=True,
    # )

    __table_args__ = (
        UniqueConstraint(
            "source_type", "source_id", "target_type", "target_id", name="uq_dependencies_unique"
        ),
        Index("idx_dependencies_source", "source_type", "source_id"),
        Index("idx_dependencies_target", "target_type", "target_id"),
    )

    def __repr__(self) -> str:
        return f"<Dependency({self.source_type}:{self.source_id} -> {self.target_type}:{self.target_id})>"


class Environment(Base):
    """Environment profile model."""

    __tablename__ = "environments"

    environment_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(30), nullable=False)
    application_versions: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    service_versions: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    config_references: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    database_dependencies: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    messaging_dependencies: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    credentials_refs: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    test_fixtures: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    health_checks: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    automation_capabilities: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def __repr__(self) -> str:
        return f"<Environment(id={self.environment_id}, name={self.name}, type={self.type})>"
