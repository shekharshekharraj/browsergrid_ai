import logging
import time
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorCollection

LOGGER = logging.getLogger("browsergrid.orchestrator.save")


def build_save_node(
    results_collection: AsyncIOMotorCollection,
    node_duration_histogram,
    checkpoint_counter,
):
    async def save_node(state: dict[str, str]) -> dict[str, str]:
        started_at = time.perf_counter()
        job_id = state.get("job_id", "unknown")
        LOGGER.info("Job %s: save_node persisting result", job_id)

        document = {
            "job_id": state.get("job_id", ""),
            "url": state.get("url", ""),
            "status": state.get("status", ""),
            "page_title": state.get("page_title", ""),
            "page_content": state.get("page_content", ""),
            "error": state.get("error", ""),
            "saved_at": datetime.now(timezone.utc),
        }

        try:
            await results_collection.update_one(
                {"job_id": state.get("job_id", "")},
                {"$set": document},
                upsert=True,
            )
            if state.get("error"):
                result = {"status": "failed"}
            else:
                result = {"status": "completed"}
        except Exception as exc:
            LOGGER.exception("Job %s: save_node failed", job_id)
            result = {
                "status": "failed",
                "error": f"save_node failed: {exc}",
            }

        node_duration_histogram.labels(node_name="save_node").observe(
            time.perf_counter() - started_at
        )
        checkpoint_counter.inc()
        return result

    return save_node
