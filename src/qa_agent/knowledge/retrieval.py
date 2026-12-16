"""Unified knowledge retrieval service combining registry and semantic search."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from qa_agent.knowledge.pinecone_client import (
    PineconeClient,
    SearchResult,
    get_pinecone_client,
)
from qa_agent.knowledge.service import KnowledgeService, get_knowledge_service
from qa_agent.registry.models import Application, Dependency, Environment, Service
from qa_agent.registry.repository import (
    ApplicationRepository,
    DependencyRepository,
    EnvironmentRepository,
    ServiceRepository,
)
from qa_agent.shared.database import get_session
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ApplicationContext:
    """Application with related knowledge."""
    application: Application
    services: list[Service]
    dependencies: list[Dependency]
    environments: list[Environment]
    knowledge: list[SearchResult]


@dataclass
class ServiceContext:
    """Service with related knowledge."""
    service: Service
    application: Application
    dependencies: list[Dependency]
    downstream_services: list[Service]
    upstream_services: list[Service]
    knowledge: list[SearchResult]


@dataclass
class RetrievalResult:
    """Result from unified knowledge retrieval."""
    query: str
    application_contexts: list[ApplicationContext]
    service_contexts: list[ServiceContext]
    knowledge_results: list[SearchResult]
    total_results: int
    retrieval_time_ms: int


class KnowledgeRetrievalService:
    """Unified service for retrieving application metadata and semantic knowledge."""

    def __init__(
        self,
        pinecone_client: PineconeClient | None = None,
        knowledge_service: KnowledgeService | None = None,
    ):
        self.pinecone_client = pinecone_client or get_pinecone_client()
        self.knowledge_service = knowledge_service or get_knowledge_service()

    async def get_application_context(
        self,
        application_id: UUID,
        include_knowledge: bool = True,
        knowledge_query: str = "",
        top_k: int = 5,
    ) -> ApplicationContext | None:
        """Get full application context with services, dependencies, and knowledge."""
        async with get_session() as session:
            app_repo = ApplicationRepository(session)
            svc_repo = ServiceRepository(session)
            dep_repo = DependencyRepository(session)
            env_repo = EnvironmentRepository(session)

            application = await app_repo.get(application_id)
            if not application:
                return None

            services = await svc_repo.list_by_application(application_id)
            dependencies = await dep_repo.list_by_source("application", application_id)
            environments = await env_repo.list_active()

            knowledge = []
            if include_knowledge:
                if knowledge_query:
                    knowledge = await self.knowledge_service.search(
                        query=knowledge_query,
                        top_k=top_k,
                        application_ids=[application_id],
                    )
                else:
                    # Search for general application knowledge
                    knowledge = await self.knowledge_service.search(
                        query=f"application {application.name}",
                        top_k=top_k,
                        application_ids=[application_id],
                    )

            return ApplicationContext(
                application=application,
                services=services,
                dependencies=dependencies,
                environments=environments,
                knowledge=knowledge,
            )

    async def get_service_context(
        self,
        service_id: UUID,
        include_knowledge: bool = True,
        knowledge_query: str = "",
        top_k: int = 5,
    ) -> ServiceContext | None:
        """Get full service context with dependencies and knowledge."""
        async with get_session() as session:
            svc_repo = ServiceRepository(session)
            app_repo = ApplicationRepository(session)
            dep_repo = DependencyRepository(session)

            service = await svc_repo.get(service_id)
            if not service:
                return None

            application = await app_repo.get(service.application_id)
            if not application:
                return None

            # Get dependencies
            dependencies = await dep_repo.list_by_source("service", service_id)
            downstream = await dep_repo.list_by_target("service", service_id)

            # Get upstream/downstream services
            downstream_services = []
            upstream_services = []
            for dep in dependencies:
                if dep.target_type == "service":
                    downstream_svc = await svc_repo.get(dep.target_id)
                    if downstream_svc:
                        downstream_services.append(downstream_svc)

            for dep in downstream:
                if dep.source_type == "service":
                    upstream_svc = await svc_repo.get(dep.source_id)
                    if upstream_svc:
                        upstream_services.append(upstream_svc)

            knowledge = []
            if include_knowledge:
                if knowledge_query:
                    knowledge = await self.knowledge_service.search(
                        query=knowledge_query,
                        top_k=5,
                        service_ids=[service_id],
                    )
                else:
                    knowledge = await self.knowledge_service.search(
                        query=f"service {service.name}",
                        top_k=5,
                        service_ids=[service_id],
                    )

            return ServiceContext(
                service=service,
                application=application,
                dependencies=dependencies,
                downstream_services=downstream_services,
                upstream_services=upstream_services,
                knowledge=knowledge,
            )

    async def get_dependency_graph(
        self,
        source_type: str,
        source_id: UUID,
        direction: str = "downstream",
        max_depth: int = 3,
    ) -> dict:
        """Get dependency graph from a source node."""
        async with get_session() as session:
            dep_repo = DependencyRepository(session)
            ServiceRepository(session)

            nodes = set()
            edges = []

            def add_node(node_type: str, node_id: UUID):
                nodes.add(f"{node_type}:{node_id}")

            def add_edge(source_type: str, source_id: UUID, target_type: str, target_id: UUID, relationship: str = "", criticality: str = "medium"):
                edges.append({
                    "source": f"{source_type}:{source_id}",
                    "target": f"{target_type}:{target_id}",
                    "relationship": relationship,
                    "criticality": criticality,
                })

            # Start with source
            add_node(source_type, source_id)

            # Traverse dependencies
            current_level = [(source_type, source_id)]
            for _depth in range(max_depth):
                next_level = []
                for node_type, node_id in current_level:
                    if direction == "downstream":
                        deps = await dep_repo.list_by_source(node_type, node_id)
                    else:
                        deps = await dep_repo.list_by_target(node_type, node_id)

                    for dep in deps:
                        add_node(dep.target_type, dep.target_id)
                        add_edge(
                            dep.source_type, dep.source_id,
                            dep.target_type, dep.target_id,
                            dep.relationship, dep.criticality
                        )
                        if dep.target_type == "service":
                            next_level.append((dep.target_type, dep.target_id))

                current_level = next_level
                if not current_level:
                    break

            return {
                "nodes": [{"id": n, "type": n.split(":")[0]} for n in nodes],
                "edges": edges,
            }

    async def search_knowledge(
        self,
        query: str,
        top_k: int = 10,
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
        source_types: list[str] = None,
        tags: list[str] = None,
    ) -> list[SearchResult]:
        """Search knowledge base with filters."""
        return await self.knowledge_service.search(
            query=query,
            top_k=top_k,
            application_ids=application_ids,
            service_ids=service_ids,
            source_types=source_types,
            tags=tags,
        )

    async def search_for_issue(
        self,
        issue_title: str,
        issue_description: str,
        error_message: str = "",
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
    ) -> dict[str, list[SearchResult]]:
        """Search for relevant knowledge for an issue."""
        return await self.knowledge_service.search_for_issue(
            issue_title=issue_title,
            issue_description=issue_description,
            error_message=error_message,
            application_ids=application_ids,
            service_ids=service_ids,
        )

    async def retrieve_for_agent(
        self,
        issue_id: UUID,
        issue_title: str,
        issue_description: str,
        error_message: str = "",
        application_ids: list[UUID] = None,
        service_ids: list[UUID] = None,
        top_k: int = 10,
    ) -> RetrievalResult:
        """Comprehensive retrieval for agent workflows."""
        start_time = datetime.utcnow()

        # Search for issue-specific knowledge
        issue_knowledge = await self.search_for_issue(
            issue_title=issue_title,
            issue_description=issue_description,
            error_message=error_message,
            application_ids=application_ids,
            service_ids=service_ids,
        )

        # Flatten knowledge results
        all_knowledge = []
        for results in issue_knowledge.values():
            all_knowledge.extend(results)

        # Deduplicate by record ID
        seen = set()
        unique_knowledge = []
        for kr in all_knowledge:
            if kr.record.id not in seen:
                seen.add(kr.record.id)
                unique_knowledge.append(kr)

        # Get application contexts
        app_contexts = []
        if application_ids:
            for app_id in application_ids:
                ctx = await self.get_application_context(app_id, knowledge_query=issue_title)
                if ctx:
                    app_contexts.append(ctx)

        # Get service contexts
        svc_contexts = []
        if service_ids:
            for svc_id in service_ids:
                ctx = await self.get_service_context(svc_id, knowledge_query=issue_title)
                if ctx:
                    svc_contexts.append(ctx)

        retrieval_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)

        return RetrievalResult(
            query=issue_title,
            application_contexts=app_contexts,
            service_contexts=svc_contexts,
            knowledge_results=unique_knowledge[:top_k],
            total_results=len(unique_knowledge),
            retrieval_time_ms=retrieval_time,
        )

    async def get_application_by_slack_channel(self, channel_id: str) -> Application | None:
        """Find application by Slack channel ID."""
        async with get_session() as session:
            app_repo = ApplicationRepository(session)
            apps = await app_repo.list(limit=1000)
            for app in apps:
                if channel_id in app.slack_channels:
                    return app
            return None

    async def get_services_by_endpoint(self, endpoint: str) -> list[Service]:
        """Find services that own a specific endpoint."""
        async with get_session() as session:
            svc_repo = ServiceRepository(session)
            services = await svc_repo.list_all(limit=1000)
            return [s for s in services if endpoint in s.api_endpoints]


# Global service instance
_retrieval_service: KnowledgeRetrievalService | None = None


def get_retrieval_service() -> KnowledgeRetrievalService:
    """Get the global retrieval service instance."""
    global _retrieval_service
    if _retrieval_service is None:
        _retrieval_service = KnowledgeRetrievalService()
    return _retrieval_service
