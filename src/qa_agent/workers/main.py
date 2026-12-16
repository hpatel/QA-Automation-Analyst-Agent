"""Temporal worker entry point for QA Agent."""

import asyncio
import signal
import sys

from temporalio.client import Client
from temporalio.worker import Worker

from qa_agent.shared.config import get_settings
from qa_agent.shared.logging import get_logger, setup_logging
from qa_agent.shared.tracing import setup_tracing
from qa_agent.workflows.activities import (
    analyze_existing_tests,
    discover_dependencies,
    generate_missing_tests,
    investigate_issue,
    report_results,
    reproduce_defect,
    select_environment,
    triage_issue,
    validate_generated_tests,
)
from qa_agent.workflows.investigation import (
    IssueInvestigationWorkflow,
    ServiceInvestigationWorkflow,
)

logger = get_logger(__name__)


async def run_worker() -> None:
    """Run the Temporal worker."""
    settings = get_settings()

    # Setup logging and tracing
    setup_logging(settings.log_level, settings.log_format)
    setup_tracing(settings.observability.service_name)

    logger.info("Starting QA Agent Temporal worker")

    # Connect to Temporal
    client = await Client.connect(
        settings.temporal.address,
        namespace=settings.temporal.namespace,
        api_key=settings.temporal.api_key if settings.temporal.api_key else None,
        # TLS config would go here for production
    )

    logger.info("Connected to Temporal", address=settings.temporal.address, namespace=settings.temporal.namespace)

    # Create worker
    worker = Worker(
        client,
        task_queue="qa-agent-tasks",
        workflows=[
            IssueInvestigationWorkflow,
            ServiceInvestigationWorkflow,
        ],
        activities=[
            triage_issue,
            investigate_issue,
            discover_dependencies,
            select_environment,
            reproduce_defect,
            analyze_existing_tests,
            generate_missing_tests,
            validate_generated_tests,
            report_results,
        ],
    )

    logger.info("Worker started", task_queue="qa-agent-tasks")

    # Handle shutdown signals
    shutdown_event = asyncio.Event()

    def signal_handler():
        logger.info("Shutdown signal received")
        shutdown_event.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            asyncio.get_running_loop().add_signal_handler(sig, signal_handler)
        except NotImplementedError:
            # Windows doesn't support add_signal_handler
            pass

    # Run worker until shutdown
    try:
        await worker.run()
    except asyncio.CancelledError:
        logger.info("Worker cancelled")
    finally:
        logger.info("Worker stopped")


def main() -> None:
    """Main entry point."""
    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        logger.info("Worker interrupted")
        sys.exit(0)
    except Exception as e:
        logger.error("Worker failed", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
