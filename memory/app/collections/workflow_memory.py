import logging
from datetime import datetime, timezone
from urllib.parse import urlparse

from weaviate.classes.query import Filter

from app.client import WORKFLOW_MEMORY_COLLECTION, get_client

LOGGER = logging.getLogger("browsergrid.memory.workflow")


def _domain(url: str) -> str:
    return urlparse(url).netloc or url


def store_workflow_result(
    job_id: str,
    url: str,
    workflow_type: str,
    result: dict,
    success: bool,
    duration_seconds: float | None = None,
) -> bool:
    client = get_client()
    if client is None:
        return False

    try:
        collection = client.collections.get(WORKFLOW_MEMORY_COLLECTION)
        extracted = result.get("page_content", "") or result.get("extracted_content", "")
        collection.data.insert(
            properties={
                "job_id": job_id,
                "url": url,
                "workflow_type": workflow_type,
                "extracted_content": str(extracted)[:8000],
                "success": success,
                "error_message": str(result.get("error", "")),
                "duration_seconds": float(duration_seconds or 0),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        return True
    except Exception as exc:
        LOGGER.warning("store_workflow_result failed: %s", exc)
        return False


def retrieve_similar_workflows(url: str, limit: int = 3) -> list[dict]:
    client = get_client()
    if client is None:
        return []

    domain = _domain(url)
    try:
        collection = client.collections.get(WORKFLOW_MEMORY_COLLECTION)
        response = collection.query.fetch_objects(
            filters=Filter.by_property("url").like(f"*{domain}*"),
            limit=limit,
        )
        results: list[dict] = []
        for item in response.objects:
            props = item.properties or {}
            results.append(
                {
                    "job_id": props.get("job_id", ""),
                    "url": props.get("url", ""),
                    "workflow_type": props.get("workflow_type", ""),
                    "extracted_content": props.get("extracted_content", ""),
                    "success": props.get("success", False),
                    "error_message": props.get("error_message", ""),
                    "duration_seconds": props.get("duration_seconds", 0),
                }
            )
        return results
    except Exception as exc:
        LOGGER.warning("retrieve_similar_workflows failed: %s", exc)
        return []
