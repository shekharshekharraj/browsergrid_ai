"""
BrowserGrid AI — Memory Service
Weaviate-backed memory API for agent context and long-term learning.

Responsibilities:
- Store and retrieve workflow memory (similar workflow patterns)
- Store and retrieve page knowledge (content/structure notes)
- Provide execution context for orchestrator runs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.client import ensure_collections, is_available
from app.collections.page_knowledge import retrieve_page_knowledge, store_page_knowledge
from app.collections.workflow_memory import (
    retrieve_similar_workflows,
    store_workflow_result,
)
from app.retrieval.context_retriever import build_execution_context

LOGGER = logging.getLogger("browsergrid.memory")


def envelope(*, success: bool, data=None, error: str | None = None) -> dict:
    from datetime import datetime, timezone

    return {
        "success": success,
        "data": data,
        "error": error,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


def _is_enveloped(obj) -> bool:
    return (
        isinstance(obj, dict)
        and set(obj.keys()) >= {"success", "data", "error", "timestamp"}
    )


class WorkflowStoreRequest(BaseModel):
    job_id: str
    url: str
    workflow_type: str = "job_search"
    result: dict
    success: bool
    duration_seconds: float | None = None


class PageStoreRequest(BaseModel):
    url: str
    content: str
    structure: str
    page_title: str = ""


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    ensure_collections()
    yield


app = FastAPI(title="BrowserGrid Memory Service", lifespan=lifespan)


@app.middleware("http")
async def envelope_middleware(request, call_next):
    if request.url.path.startswith("/docs") or request.url.path.startswith("/openapi"):
        return await call_next(request)

    response = await call_next(request)
    content_type = (response.headers.get("content-type") or "").lower()
    if "application/json" not in content_type:
        return response

    body = getattr(response, "body", None)
    if not body:
        return response

    import json as _json

    try:
        payload = _json.loads(body.decode("utf-8"))
    except Exception:
        return response

    if _is_enveloped(payload):
        return response

    headers = dict(response.headers)
    headers.pop("content-length", None)
    return JSONResponse(
        status_code=response.status_code,
        content=envelope(success=response.status_code < 400, data=payload, error=None),
        headers=headers,
    )


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "weaviate": is_available()}


@app.post("/memory/workflow")
async def store_workflow(payload: WorkflowStoreRequest) -> dict:
    stored = store_workflow_result(
        payload.job_id,
        payload.url,
        payload.workflow_type,
        payload.result,
        payload.success,
        payload.duration_seconds,
    )
    return {"stored": stored}


@app.get("/memory/workflow/similar")
async def similar_workflows(url: str, limit: int = 3) -> dict:
    return {"items": retrieve_similar_workflows(url, limit=limit)}


@app.post("/memory/page")
async def store_page(payload: PageStoreRequest) -> dict:
    stored = store_page_knowledge(
        payload.url,
        payload.content,
        payload.structure,
        payload.page_title,
    )
    return {"stored": stored}


@app.get("/memory/page")
async def get_page(url: str) -> dict:
    page = retrieve_page_knowledge(url)
    return {"page": page}


@app.get("/memory/context")
async def get_context(url: str) -> dict:
    return build_execution_context(url)
