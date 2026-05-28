"""
BrowserGrid AI — Orchestrator Service
LangGraph-powered agentic orchestration for browser workflows.

Responsibilities:
- Execute the LangGraph workflow graph with checkpointing
- Route LLM calls via the configured gateway
- Coordinate workers and persist results/usage
"""

import logging
import os
from contextlib import asynccontextmanager

import certifi
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from motor.motor_asyncio import AsyncIOMotorClient
from prometheus_client import Counter, Histogram
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.agents.failure_agent import configure_failure_agent
from app.browser.session import set_session_collection
from app.graphs.job_search_graph import build_job_search_graph
from app.services.ai_gateway import set_llm_usage_collection

LOGGER = logging.getLogger("browsergrid.orchestrator")

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
POSTGRES_CHECKPOINTER_URI = os.getenv(
    "POSTGRES_CHECKPOINTER_URI",
    "postgresql://admin:admin123@postgres:5432/browsergrid",
)
MONGO_URL = os.getenv("MONGO_URL")
MONGO_DB = os.getenv("MONGO_DB", "browsergrid_logs")
MONGO_COLLECTION = os.getenv("MONGO_COLLECTION", "workflow_results")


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

GRAPH_EXECUTIONS_TOTAL = Counter(
    "graph_executions_total",
    "Total number of LangGraph executions.",
)
GRAPH_NODE_DURATION_SECONDS = Histogram(
    "graph_node_duration_seconds",
    "Duration of each LangGraph node execution in seconds.",
    ["node_name"],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30),
)
GRAPH_FAILURES_TOTAL = Counter(
    "graph_failures_total",
    "Total number of graph executions that failed.",
)
CHECKPOINT_SAVES_TOTAL = Counter(
    "checkpoint_saves_total",
    "Estimated number of checkpoint saves performed by LangGraph nodes.",
)


class JobSearchRunRequest(BaseModel):
    job_id: str
    url: str
    workflow_type: str = "job_search"
    resume: bool = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    if not MONGO_URL:
        raise RuntimeError("MONGO_URL is required for the orchestrator.")

    redis_client = Redis.from_url(REDIS_URL, decode_responses=True)
    mongo_client = AsyncIOMotorClient(
        MONGO_URL,
        serverSelectionTimeoutMS=15000,
        tlsCAFile=certifi.where(),
    )
    checkpointer_context = AsyncPostgresSaver.from_conn_string(
        POSTGRES_CHECKPOINTER_URI
    )
    checkpointer = None

    try:
        await redis_client.ping()
        await mongo_client.admin.command("ping")
        checkpointer = await checkpointer_context.__aenter__()
        await checkpointer.setup()
    except Exception:
        await redis_client.aclose()
        mongo_client.close()
        if checkpointer is not None:
            await checkpointer_context.__aexit__(None, None, None)
        raise

    results_collection = mongo_client[MONGO_DB][MONGO_COLLECTION]
    llm_usage_collection = mongo_client[MONGO_DB]["llm_usage"]
    failure_analyses_collection = mongo_client[MONGO_DB]["failure_analyses"]
    session_collection = mongo_client[MONGO_DB]["browser_sessions"]

    set_llm_usage_collection(llm_usage_collection)
    set_session_collection(session_collection)
    configure_failure_agent(failure_analyses_collection, redis_client)

    app.state.redis = redis_client
    app.state.mongo_client = mongo_client
    app.state.checkpointer = checkpointer
    app.state.checkpointer_context = checkpointer_context
    app.state.graph = build_job_search_graph(
        results_collection,
        checkpointer,
        GRAPH_NODE_DURATION_SECONDS,
        CHECKPOINT_SAVES_TOTAL,
    )

    try:
        yield
    finally:
        await redis_client.aclose()
        mongo_client.close()
        await checkpointer_context.__aexit__(None, None, None)


app = FastAPI(title="BrowserGrid AI Orchestrator", lifespan=lifespan)
Instrumentator().instrument(app).expose(app, include_in_schema=False, endpoint="/metrics")


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content=envelope(success=False, data=None, error=str(exc.detail)),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=envelope(success=False, data=None, error=str(exc)),
    )


@app.middleware("http")
async def envelope_middleware(request: Request, call_next):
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
async def healthcheck(request: Request) -> dict[str, str]:
    redis_client: Redis = request.app.state.redis
    try:
        await redis_client.ping()
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Redis connection unavailable.",
        ) from exc

    return {"status": "ok"}


@app.post("/workflows/job_search/run")
async def run_job_search_workflow(
    payload: JobSearchRunRequest,
    request: Request,
) -> dict[str, str]:
    if payload.workflow_type != "job_search":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported workflow_type.",
        )

    config = {"configurable": {"thread_id": payload.job_id}}
    checkpointer = request.app.state.checkpointer
    graph = request.app.state.graph

    try:
        GRAPH_EXECUTIONS_TOTAL.inc()
        checkpoint_tuple = await checkpointer.aget_tuple(config)
        initial_state = {
            "job_id": payload.job_id,
            "url": payload.url,
            "status": "processing",
            "page_title": "",
            "page_content": "",
            "page_structure": "",
            "browser_launch_duration_seconds": 0.0,
            "error": "",
            "retry_count": 0,
            "memory_context": "",
            "validation_passed": False,
            "use_session": False,
        }
        graph_input = None if payload.resume and checkpoint_tuple is not None else initial_state

        LOGGER.info(
            "Executing job_search graph for job %s (resume=%s)",
            payload.job_id,
            payload.resume,
        )
        result = await graph.ainvoke(graph_input, config=config)
        if result.get("status") == "failed":
            GRAPH_FAILURES_TOTAL.inc()
    except Exception as exc:
        LOGGER.exception("Job %s: orchestrator execution failed", payload.job_id)
        GRAPH_FAILURES_TOTAL.inc()
        result = {
            "job_id": payload.job_id,
            "url": payload.url,
            "status": "failed",
            "page_title": "",
            "page_content": "",
            "browser_launch_duration_seconds": 0.0,
            "error": f"orchestrator execution failed: {exc}",
        }

    return result
