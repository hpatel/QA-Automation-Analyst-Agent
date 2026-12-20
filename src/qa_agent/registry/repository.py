"""Repository layer for Application and Service Registry."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from qa_agent.registry.models import Application, Dependency, Environment, Service
from qa_agent.shared.schemas import (
    ApplicationCreate,
    ApplicationUpdate,
    DependencyCreate,
    EnvironmentCreate,
    ServiceCreate,
    ServiceUpdate,
)


class ApplicationRepository:
    """Repository for Application operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: ApplicationCreate) -> Application:
        """Create a new application."""
        app = Application(**data.model_dump())
        self.session.add(app)
        await self.session.flush()
        await self.session.refresh(app)
        return app

    async def get(self, application_id: UUID) -> Application | None:
        """Get application by ID."""
        result = await self.session.execute(
            select(Application)
            .options(selectinload(Application.services))
            .where(Application.application_id == application_id)
        )
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Application | None:
        """Get application by name."""
        result = await self.session.execute(
            select(Application).where(Application.name == name)
        )
        return result.scalar_one_or_none()

    async def list(
        self, limit: int = 100, offset: int = 0
    ) -> list[Application]:
        """List applications with pagination."""
        result = await self.session.execute(
            select(Application)
            .order_by(Application.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update(
        self, application_id: UUID, data: ApplicationUpdate
    ) -> Application | None:
        """Update application."""
        app = await self.get(application_id)
        if not app:
            return None
        values = data.model_dump(exclude_unset=True) if hasattr(data, "model_dump") else data
        for field, value in values.items():
            setattr(app, field, value)
        await self.session.flush()
        await self.session.refresh(app)
        return app

    async def delete(self, application_id: UUID) -> bool:
        """Delete application."""
        app = await self.get(application_id)
        if not app:
            return False
        await self.session.delete(app)
        await self.session.flush()
        return True


class ServiceRepository:
    """Repository for Service operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: ServiceCreate) -> Service:
        """Create a new service."""
        service = Service(**data.model_dump())
        self.session.add(service)
        await self.session.flush()
        await self.session.refresh(service)
        return service

    async def get(self, service_id: UUID) -> Service | None:
        """Get service by ID."""
        result = await self.session.execute(
            select(Service).where(Service.service_id == service_id)
        )
        return result.scalar_one_or_none()

    async def get_by_name(self, application_id: UUID, name: str) -> Service | None:
        """Get service by name within application."""
        result = await self.session.execute(
            select(Service).where(
                Service.application_id == application_id, Service.name == name
            )
        )
        return result.scalar_one_or_none()

    async def list_by_application(
        self, application_id: UUID, limit: int = 100, offset: int = 0
    ) -> list[Service]:
        """List services for an application."""
        result = await self.session.execute(
            select(Service)
            .where(Service.application_id == application_id)
            .order_by(Service.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def list_all(self, limit: int = 100, offset: int = 0) -> list[Service]:
        """List all services."""
        result = await self.session.execute(
            select(Service)
            .order_by(Service.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update(
        self, service_id: UUID, data: ServiceUpdate
    ) -> Service | None:
        """Update service."""
        service = await self.get(service_id)
        if not service:
            return None
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(service, field, value)
        await self.session.flush()
        await self.session.refresh(service)
        return service

    async def delete(self, service_id: UUID) -> bool:
        """Delete service."""
        service = await self.get(service_id)
        if not service:
            return False
        await self.session.delete(service)
        return True


class DependencyRepository:
    """Repository for Dependency operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: DependencyCreate) -> Dependency:
        """Create a new dependency."""
        dep = Dependency(**data.model_dump())
        self.session.add(dep)
        await self.session.flush()
        await self.session.refresh(dep)
        return dep

    async def get(self, dependency_id: UUID) -> Dependency | None:
        """Get dependency by ID."""
        result = await self.session.execute(
            select(Dependency).where(Dependency.dependency_id == dependency_id)
        )
        return result.scalar_one_or_none()

    async def list_by_source(
        self, source_type: str, source_id: UUID
    ) -> list[Dependency]:
        """List dependencies from a source."""
        result = await self.session.execute(
            select(Dependency).where(
                Dependency.source_type == source_type, Dependency.source_id == source_id
            )
        )
        return list(result.scalars().all())

    async def list_by_target(
        self, target_type: str, target_id: UUID
    ) -> list[Dependency]:
        """List dependencies to a target."""
        result = await self.session.execute(
            select(Dependency).where(
                Dependency.target_type == target_type, Dependency.target_id == target_id
            )
        )
        return list(result.scalars().all())

    async def get_dependency_graph(
        self, source_type: str, source_id: UUID, direction: str = "downstream"
    ) -> list[Dependency]:
        """Get dependency graph from a source."""
        if direction == "downstream":
            return await self.list_by_source(source_type, source_id)
        elif direction == "upstream":
            return await self.list_by_target(source_type, source_id)
        else:
            # Both directions
            downstream = await self.list_by_source(source_type, source_id)
            upstream = await self.list_by_target(source_type, source_id)
            return downstream + upstream

    async def delete(self, dependency_id: UUID) -> bool:
        """Delete dependency."""
        dep = await self.get(dependency_id)
        if not dep:
            return False
        await self.session.delete(dep)
        return True


class EnvironmentRepository:
    """Repository for Environment operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: EnvironmentCreate) -> Environment:
        """Create a new environment."""
        env = Environment(**data.model_dump())
        self.session.add(env)
        await self.session.flush()
        await self.session.refresh(env)
        return env

    async def get(self, environment_id: UUID) -> Environment | None:
        """Get environment by ID."""
        result = await self.session.execute(
            select(Environment).where(Environment.environment_id == environment_id)
        )
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Environment | None:
        """Get environment by name."""
        result = await self.session.execute(
            select(Environment).where(Environment.name == name)
        )
        return result.scalar_one_or_none()

    async def list_active(self) -> list[Environment]:
        """List active environments."""
        result = await self.session.execute(
            select(Environment)
            .where(Environment.is_active)
            .order_by(Environment.name)
        )
        return list(result.scalars().all())

    async def list_all(self, limit: int = 100, offset: int = 0) -> list[Environment]:
        """List all environments."""
        result = await self.session.execute(
            select(Environment)
            .order_by(Environment.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update(
        self, environment_id: UUID, data: dict
    ) -> Environment | None:
        """Update environment."""
        env = await self.get(environment_id)
        if not env:
            return None
        for field, value in data.items():
            if hasattr(env, field):
                setattr(env, field, value)
        await self.session.flush()
        await self.session.refresh(env)
        return env

    async def delete(self, environment_id: UUID) -> bool:
        """Delete environment."""
        env = await self.get(environment_id)
        if not env:
            return False
        await self.session.delete(env)
        return True
