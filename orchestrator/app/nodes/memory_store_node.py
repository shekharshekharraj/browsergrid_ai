import logging
import time
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorCollection

from app.agents.failure_agent import schedule_failure_analysis
from app.memory_client import store_workflow_memory

LOGGER = logging.getLogger("browsergrid.orchestrator.memory_store")


def build_memory_store_node(
    results_collection: AsyncIOMotorCollection,
    node_duration_histogram,
    checkpoint_counter,
):
    async def memory_store_node(state: dict) -> dict:
        started_at = time.perf_counter()
        job_id = state.get("job_id", "unknown")
        LOGGER.info("Job %s: memory_store_node", job_id)

        final_status = "completed"
        if state.get("error") or state.get("status") == "failed" or not state.get(
            "validation_passed", True
        ):
            final_status = "failed"

        document = {
            "job_id": state.get("job_id", ""),
            "url": state.get("url", ""),
            "status": final_status,
            "page_title": state.get("page_title", ""),
            "page_content": state.get("page_content", ""),
            "page_structure": state.get("page_structure", ""),
            "error": state.get("error", ""),
            "execution_strategy": state.get("execution_strategy", ""),
            "saved_at": datetime.now(timezone.utc),
        }

        try:
            await results_collection.update_one(
                {"job_id": state.get("job_id", "")},
                {"$set": document},
                upsert=True,
            )
        except Exception as exc:
            LOGGER.exception("Job %s: memory_store_node mongo save failed", job_id)
            final_status = "failed"
            document["error"] = f"memory_store_node failed: {exc}"

        duration = float(state.get("duration_seconds", 0) or 0)
        await store_workflow_memory(
            job_id,
            state.get("url", ""),
            document,
            final_status == "completed",
            duration,
        )

        if final_status == "failed":
            schedule_failure_analysis(job_id, document.get("error", "Workflow failed"))

        node_duration_histogram.labels(node_name="memory_store_node").observe(
            time.perf_counter() - started_at
        )
        checkpoint_counter.inc()

        return {
            "status": final_status,
            "page_title": state.get("page_title", ""),
            "page_content": state.get("page_content", ""),
            "browser_launch_duration_seconds": state.get(
                "browser_launch_duration_seconds", 0.0
            ),
            "error": document.get("error", ""),
        }

    return memory_store_node
