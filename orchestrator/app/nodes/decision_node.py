import logging
import time

from app.agents.decision_agent import decide_execution_strategy

LOGGER = logging.getLogger("browsergrid.orchestrator.decision")


def build_decision_node(node_duration_histogram, checkpoint_counter):
    async def decision_node(state: dict) -> dict:
        started_at = time.perf_counter()
        job_id = state.get("job_id", "unknown")
        LOGGER.info("Job %s: decision_node", job_id)

        if state.get("error"):
            result = {"execution_strategy": "retry_cautious"}
        else:
            result = await decide_execution_strategy(state)

        node_duration_histogram.labels(node_name="decision_node").observe(
            time.perf_counter() - started_at
        )
        checkpoint_counter.inc()
        return result

    return decision_node
