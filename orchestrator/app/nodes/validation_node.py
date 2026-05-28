import logging
import time

LOGGER = logging.getLogger("browsergrid.orchestrator.validation")

MIN_CONTENT_LENGTH = 50
MAX_RETRIES = 3


def build_validation_node(node_duration_histogram, checkpoint_counter):
    async def validation_node(state: dict) -> dict:
        started_at = time.perf_counter()
        job_id = state.get("job_id", "unknown")
        content = state.get("page_content", "")
        retry_count = int(state.get("retry_count", 0))

        passed = len(content.strip()) >= MIN_CONTENT_LENGTH and not state.get("error")
        LOGGER.info(
            "Job %s: validation_node passed=%s content_len=%s",
            job_id,
            passed,
            len(content),
        )

        if passed:
            result = {"validation_passed": True, "status": "validated"}
        else:
            retry_count += 1
            result = {
                "validation_passed": False,
                "retry_count": retry_count,
                "status": "failed" if retry_count >= MAX_RETRIES else "processing",
                "error": state.get("error") or "Validation failed: insufficient extracted content",
            }

        node_duration_histogram.labels(node_name="validation_node").observe(
            time.perf_counter() - started_at
        )
        checkpoint_counter.inc()
        return result

    return validation_node


def validation_router(state: dict) -> str:
    if state.get("validation_passed"):
        return "memory_store_node"
    if int(state.get("retry_count", 0)) >= MAX_RETRIES:
        return "memory_store_node"
    return "browser_agent_node"
