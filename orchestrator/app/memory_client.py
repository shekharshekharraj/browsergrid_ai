import logging
import os
from typing import Any

import httpx

LOGGER = logging.getLogger("browsergrid.orchestrator.memory")

MEMORY_SERVICE_URL = os.getenv("MEMORY_SERVICE_URL", "http://memory:8082")
_TIMEOUT = httpx.Timeout(15.0, connect=5.0)


async def _request(method: str, path: str, **kwargs) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.request(method, f"{MEMORY_SERVICE_URL}{path}", **kwargs)
            response.raise_for_status()
            return response.json()
    except Exception as exc:
        LOGGER.warning("Memory service call failed %s %s: %s", method, path, exc)
        return {}


async def get_execution_context(url: str) -> dict[str, Any]:
    data = await _request("GET", "/memory/context", params={"url": url})
    return data or {"context_text": "", "page_knowledge": None, "similar_workflows": []}


async def store_workflow_memory(
    job_id: str,
    url: str,
    result: dict,
    success: bool,
    duration_seconds: float | None,
) -> None:
    await _request(
        "POST",
        "/memory/workflow",
        json={
            "job_id": job_id,
            "url": url,
            "workflow_type": "job_search",
            "result": result,
            "success": success,
            "duration_seconds": duration_seconds,
        },
    )


async def store_page_memory(
    url: str,
    content: str,
    structure: str,
    page_title: str = "",
) -> None:
    await _request(
        "POST",
        "/memory/page",
        json={
            "url": url,
            "content": content,
            "structure": structure,
            "page_title": page_title,
        },
    )
