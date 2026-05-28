import logging
import os
import time

from app.agents.browser_agent import run_browser_agent, run_legacy_fallback

LOGGER = logging.getLogger("browsergrid.orchestrator.browser_agent_node")

USE_LEGACY_FALLBACK = os.getenv("USE_LEGACY_FALLBACK", "true").lower() == "true"


def build_browser_agent_node(node_duration_histogram, checkpoint_counter, legacy_nodes):
    async def browser_agent_node(state: dict) -> dict:
        started_at = time.perf_counter()
        job_id = state.get("job_id", "unknown")
        LOGGER.info("Job %s: browser_agent_node", job_id)

        if state.get("error"):
            node_duration_histogram.labels(node_name="browser_agent_node").observe(
                time.perf_counter() - started_at
            )
            checkpoint_counter.inc()
            return {"status": "failed"}

        result = await run_browser_agent(state)
        if (
            USE_LEGACY_FALLBACK
            and (result.get("status") == "failed" or not result.get("page_content"))
        ):
            LOGGER.warning("Job %s: falling back to legacy navigate/extract nodes", job_id)
            result = await run_legacy_fallback(state, legacy_nodes)

        node_duration_histogram.labels(node_name="browser_agent_node").observe(
            time.perf_counter() - started_at
        )
        checkpoint_counter.inc()
        return result

    return browser_agent_node
