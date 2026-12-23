"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import setup_logging
from qa_agent.shared.tracing import setup_tracing


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    settings = get_settings()

    # Setup logging
    setup_logging(settings.log_level, settings.log_format)

    # Setup tracing
    setup_tracing(settings.observability.service_name)

    # Startup logic here (database connections, etc.)
    yield

    # Shutdown logic here


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="QA Agent Platform API",
        description="Autonomous AI-powered QA automation platform",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.app_env == "development" else None,
        redoc_url="/redoc" if settings.app_env == "development" else None,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.app_env == "development" else [],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Health check endpoint
    @app.get("/health")
    async def health_check():
        return {
            "status": "healthy",
            "version": "0.1.0",
            "environment": settings.app_env,
        }

    # Include API routers
    from qa_agent.api.routes import (
        applications,
        dependencies,
        environments,
        issues,
        services,
        test_executions,
        workflows,
    )

    app.include_router(issues.router, prefix="/api/v1")
    app.include_router(applications.router, prefix="/api/v1")
    app.include_router(services.router, prefix="/api/v1")
    app.include_router(dependencies.router, prefix="/api/v1")
    app.include_router(environments.router, prefix="/api/v1")
    app.include_router(workflows.router, prefix="/api/v1")
    app.include_router(test_executions.router, prefix="/api/v1")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "qa_agent.api.main:app" if settings.app_env == "development" else app,
        host=settings.api_host,
        port=settings.api_port,
        workers=settings.api_workers,
        reload=settings.app_env == "development",
    )
