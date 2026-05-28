import logging
import time

from app.memory_client import get_execution_context

LOGGER = logging.getLogger("browsergrid.orchestrator.memory_check")


def build_memory_check_node(node_duration_histogram, checkpoint_counter):
    async def memory_check_node(state: dict) -> dict:
        started_at = time.perf_counter()
        job_id = state.get("job_id", "unknown")
        url = state.get("url", "")
        LOGGER.info("Job %s: memory_check_node for %s", job_id, url)

        context = await get_execution_context(url)
        result = {
            "memory_context": context.get("context_text", ""),
            "page_knowledge": context.get("page_knowledge"),
            "similar_workflows": context.get("similar_workflows", []),
        }

        node_duration_histogram.labels(node_name="memory_check_node").observe(
            time.perf_counter() - started_at
        )
        checkpoint_counter.inc()
        return result

    return memory_check_node
