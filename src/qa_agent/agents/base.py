"""Base agent class for LangGraph agents."""

import time
from abc import ABC, abstractmethod

from qa_agent.agents.state import AgentState
from qa_agent.shared.logging import get_logger

logger = get_logger(__name__)


class BaseAgent(ABC):
    """Base class for all QA agents."""

    def __init__(self, name: str, max_retries: int = 3, model: str = "gemini-1.5-pro", model_version: str = "1.0", prompt_version: str = "1.0"):
        self.name = name
        self.max_retries = max_retries
        self.model = model
        self.model_version = model_version
        self.prompt_version = prompt_version

    @abstractmethod
    async def execute(self, state: AgentState) -> AgentState:
        """Execute the agent's logic and return updated state."""
        pass

    def get_name(self) -> str:
        """Return agent name."""
        return self.name

    def get_required_tools(self) -> list[str]:
        """Return list of tool names this agent needs."""
        return []

    async def run_with_retry(self, state: AgentState) -> AgentState:
        """Run agent with retry logic and observability."""
        start_time = time.time()

        while state.can_retry(self.name, self.max_retries):
            try:
                state.update_agent(self.name)

                # Record start event
                state.record_agent_event(
                    agent=self.name,
                    event_type="start",
                    model=self.model,
                    model_version=self.model_version,
                    prompt_version=self.prompt_version,
                )

                result = await self.execute(state)

                # Record success event
                duration_ms = int((time.time() - start_time) * 1000)
                state.record_agent_event(
                    agent=self.name,
                    event_type="success",
                    model=self.model,
                    model_version=self.model_version,
                    prompt_version=self.prompt_version,
                    duration_ms=duration_ms,
                    decision="completed",
                )

                logger.info(
                    "Agent completed",
                    agent=self.name,
                    duration_ms=duration_ms,
                    workflow_id=state.workflow_id,
                )

                return result

            except Exception as e:
                duration_ms = int((time.time() - start_time) * 1000)
                retry_count = state.increment_retry(self.name)

                if retry_count >= self.max_retries:
                    state.add_error(self.name, str(e), recoverable=False)
                    state.record_agent_event(
                        agent=self.name,
                        event_type="failure",
                        model=self.model,
                        model_version=self.model_version,
                        prompt_version=self.prompt_version,
                        duration_ms=duration_ms,
                        decision="max_retries_exceeded",
                        metadata={"error": str(e)},
                    )
                    logger.error(
                        "Agent failed after max retries",
                        agent=self.name,
                        error=str(e),
                        workflow_id=state.workflow_id,
                    )
                    raise

                state.add_error(self.name, f"Retry {retry_count}/{self.max_retries}: {e}", recoverable=True)
                state.record_agent_event(
                    agent=self.name,
                    event_type="retry",
                    model=self.model,
                    model_version=self.model_version,
                    prompt_version=self.prompt_version,
                    duration_ms=duration_ms,
                    decision=f"retry_{retry_count}",
                    metadata={"error": str(e)},
                )

                logger.warning(
                    "Agent retry",
                    agent=self.name,
                    retry=retry_count,
                    max_retries=self.max_retries,
                    error=str(e),
                    workflow_id=state.workflow_id,
                )

                # Wait before retry (exponential backoff)
                import asyncio
                await asyncio.sleep(2 ** retry_count)

        return state
