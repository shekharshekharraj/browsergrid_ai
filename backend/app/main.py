"""
BrowserGrid AI — Backend API
Workflow submission, status, and log streaming API.

Responsibilities:
- Accept workflows and enqueue them to Redis
- Stream logs to the dashboard (WebSocket)
- Expose workflow results and operational metrics
"""

import asyncio
import json
import os
import time
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Gauge, Histogram
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import RedisError

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
MONGO_URL = os.getenv("MONGO_URL")
MONGO_DB = os.getenv("MONGO_DB", "browsergrid_logs")
QUEUE_NAME = os.getenv("QUEUE_NAME", "task_queue")
PENDING_WORKFLOWS_KEY = os.getenv("PENDING_WORKFLOWS_KEY", "pending_workflows")
ACTIVE_WORKERS_KEY = os.getenv("ACTIVE_WORKERS_KEY", "active_workers")
WORKFLOW_HISTORY_KEY = os.getenv("WORKFLOW_HISTORY_KEY", "workflow_history")
LOG_CHANNEL = os.getenv("LOG_CHANNEL", "browsergrid:logs")
WORKER_HEARTBEAT_TTL_SECONDS = int(os.getenv("WORKER_HEARTBEAT_TTL_SECONDS", "30"))
METRICS_POLL_INTERVAL_SECONDS = float(os.getenv("METRICS_POLL_INTERVAL_SECONDS", "5"))
MAX_LOG_BUFFER = 500
MAX_WORKFLOW_HISTORY = 50

WORKFLOWS_SUBMITTED_TOTAL = Counter(
    "workflows_submitted_total",
    "Total number of workflows submitted.",
)
WORKFLOWS_COMPLETED_TOTAL = Counter(
    "workflows_completed_total",
    "Total number of workflows completed successfully.",
)
WORKFLOWS_FAILED_TOTAL = Counter(
    "workflows_failed_total",
    "Total number of workflows that failed.",
)
WORKFLOW_DURATION_SECONDS = Histogram(
    "workflow_duration_seconds",
    "End-to-end workflow duration in seconds.",
    buckets=(0.25, 0.5, 1, 2, 5, 10, 30, 60, 120),
)
ACTIVE_WORKERS_COUNT = Gauge(
    "active_workers_count",
    "Number of workers with fresh heartbeats.",
)
REDIS_QUEUE_DEPTH = Gauge(
    "redis_queue_depth",
    "Current Redis queue depth.",
)


def status_key(job_id: str) -> str:
    return f"job:{job_id}:status"


def error_key(job_id: str) -> str:
    return f"job:{job_id}:error"


def job_payload_key(job_id: str) -> str:
    return f"job:{job_id}:payload"


def job_result_key(job_id: str) -> str:
    return f"job:{job_id}:result"


def metrics_recorded_key(job_id: str) -> str:
    return f"job:{job_id}:metrics_recorded"


def worker_heartbeat_key(worker_id: str) -> str:
    return f"worker:{worker_id}:heartbeat"


def worker_stats_key(worker_id: str) -> str:
    return f"worker:{worker_id}:stats"


class WorkflowSubmitRequest(BaseModel):
    url: str
    workflow_type: str = "job_search"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def envelope(*, success: bool, data: Any = None, error: str | None = None) -> dict[str, Any]:
    return {
        "success": success,
        "data": data,
        "error": error,
        "timestamp": utc_now_iso().replace("+00:00", "Z"),
    }


def _is_enveloped(obj: Any) -> bool:
    return (
        isinstance(obj, dict)
        and set(obj.keys()) >= {"success", "data", "error", "timestamp"}
    )


def parse_duration_seconds(submitted_at: str | None, completed_at: str | None) -> float | None:
    if not submitted_at:
        return None
    try:
        start = float(submitted_at)
    except ValueError:
        return None
    if completed_at:
        try:
            return max(0.0, float(completed_at) - start)
        except ValueError:
            pass
    return max(0.0, time.time() - start)


def infer_nodes(status: str) -> list[dict[str, str]]:
    node_names = [
        "memory_check_node",
        "decision_node",
        "browser_agent_node",
        "validation_node",
        "memory_store_node",
    ]
    if status == "queued":
        return [{"name": name, "status": "pending"} for name in node_names]
    if status == "processing":
        return [
            {"name": "memory_check_node", "status": "completed"},
            {"name": "decision_node", "status": "completed"},
            {"name": "browser_agent_node", "status": "in_progress"},
            {"name": "validation_node", "status": "pending"},
            {"name": "memory_store_node", "status": "pending"},
        ]
    if status == "completed":
        return [{"name": name, "status": "completed"} for name in node_names]
    if status == "failed":
        return [
            {"name": "memory_check_node", "status": "completed"},
            {"name": "decision_node", "status": "completed"},
            {"name": "browser_agent_node", "status": "completed"},
            {"name": "validation_node", "status": "completed"},
            {"name": "memory_store_node", "status": "failed"},
        ]
    return [{"name": name, "status": "pending"} for name in node_names]


def failure_analysis_key(job_id: str) -> str:
    return f"job:{job_id}:failure_analysis"


async def append_log(
    app: FastAPI,
    level: str,
    service: str,
    message: str,
    job_id: str | None = None,
) -> None:
    entry = {
        "timestamp": utc_now_iso(),
        "level": level,
        "service": service,
        "message": message,
        "job_id": job_id or "",
    }
    app.state.log_buffer.append(entry)
    dead_connections: list[WebSocket] = []
    for websocket in app.state.log_connections:
        try:
            await websocket.send_json(entry)
        except Exception:
            dead_connections.append(websocket)
    for websocket in dead_connections:
        app.state.log_connections.discard(websocket)


async def count_active_workers(redis_client: Redis) -> int:
    active_worker_ids = await redis_client.smembers(ACTIVE_WORKERS_KEY)
    stale_worker_ids: list[str] = []
    active_count = 0

    for worker_id in active_worker_ids:
        if await redis_client.exists(worker_heartbeat_key(worker_id)):
            active_count += 1
        else:
            stale_worker_ids.append(worker_id)

    if stale_worker_ids:
        await redis_client.srem(ACTIVE_WORKERS_KEY, *stale_worker_ids)

    ACTIVE_WORKERS_COUNT.set(active_count)
    return active_count


async def update_live_gauges(redis_client: Redis) -> None:
    REDIS_QUEUE_DEPTH.set(await redis_client.llen(QUEUE_NAME))
    await count_active_workers(redis_client)


async def record_terminal_metrics(
    redis_client: Redis,
    job_id: str,
    current_status: str,
    app: FastAPI | None = None,
) -> None:
    if current_status not in {"completed", "failed"}:
        return

    first_record = await redis_client.set(metrics_recorded_key(job_id), "1", nx=True)
    if first_record:
        submitted_at = await redis_client.hget(job_payload_key(job_id), "submitted_at")
        await redis_client.hset(job_payload_key(job_id), "completed_at", str(time.time()))
        if submitted_at:
            WORKFLOW_DURATION_SECONDS.observe(max(0.0, time.time() - float(submitted_at)))

        if current_status == "completed":
            WORKFLOWS_COMPLETED_TOTAL.inc()
        else:
            WORKFLOWS_FAILED_TOTAL.inc()

        if app is not None:
            level = "INFO" if current_status == "completed" else "ERROR"
            await append_log(
                app,
                level,
                "backend",
                f"Workflow {job_id} {current_status}",
                job_id,
            )

    await redis_client.srem(PENDING_WORKFLOWS_KEY, job_id)


async def metrics_poll_loop(app: FastAPI, redis_client: Redis, stop_event: asyncio.Event) -> None:
    while not stop_event.is_set():
        try:
            await update_live_gauges(redis_client)
            pending_job_ids = await redis_client.smembers(PENDING_WORKFLOWS_KEY)
            for job_id in pending_job_ids:
                current_status = await redis_client.get(status_key(job_id))
                if current_status is not None:
                    await record_terminal_metrics(redis_client, job_id, current_status, app)

            await asyncio.wait_for(stop_event.wait(), timeout=METRICS_POLL_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            continue
        except RedisError:
            await asyncio.sleep(METRICS_POLL_INTERVAL_SECONDS)


async def log_subscriber_loop(app: FastAPI, redis_client: Redis, stop_event: asyncio.Event) -> None:
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(LOG_CHANNEL)
    try:
        while not stop_event.is_set():
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message is None:
                if stop_event.is_set():
                    break
                continue
            if message.get("type") != "message":
                continue
            raw_data = message.get("data")
            if not raw_data:
                continue
            try:
                entry = json.loads(raw_data)
            except json.JSONDecodeError:
                continue
            app.state.log_buffer.append(entry)
            dead_connections: list[WebSocket] = []
            for websocket in app.state.log_connections:
                try:
                    await websocket.send_json(entry)
                except Exception:
                    dead_connections.append(websocket)
            for websocket in dead_connections:
                app.state.log_connections.discard(websocket)
    finally:
        await pubsub.unsubscribe(LOG_CHANNEL)
        await pubsub.aclose()


async def build_workflow_summary(redis_client: Redis, job_id: str) -> dict[str, Any] | None:
    current_status = await redis_client.get(status_key(job_id))
    if current_status is None:
        return None

    payload_data = await redis_client.hgetall(job_payload_key(job_id))
    submitted_at = payload_data.get("submitted_at")
    completed_at = payload_data.get("completed_at")
    duration = parse_duration_seconds(submitted_at, completed_at)
    if current_status in {"queued", "processing"}:
        duration = parse_duration_seconds(submitted_at, None)

    created_at = (
        datetime.fromtimestamp(float(submitted_at), tz=timezone.utc).isoformat()
        if submitted_at
        else None
    )
    completed_at_iso = (
        datetime.fromtimestamp(float(completed_at), tz=timezone.utc).isoformat()
        if completed_at
        else None
    )

    return {
        "job_id": job_id,
        "status": current_status,
        "url": payload_data.get("url", ""),
        "workflow_type": payload_data.get("workflow_type", "job_search"),
        "created_at": created_at,
        "completed_at": completed_at_iso,
        "duration_seconds": round(duration, 2) if duration is not None else None,
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    redis_client = Redis.from_url(REDIS_URL, decode_responses=True)
    metrics_stop_event = asyncio.Event()
    mongo_client = None
    try:
        await redis_client.ping()
    except RedisError as exc:
        await redis_client.aclose()
        raise RuntimeError("Unable to connect to Redis.") from exc

    if MONGO_URL:
        import certifi
        from motor.motor_asyncio import AsyncIOMotorClient

        mongo_client = AsyncIOMotorClient(MONGO_URL, tlsCAFile=certifi.where())
        await mongo_client.admin.command("ping")
        app.state.mongo_client = mongo_client
        app.state.llm_usage_collection = mongo_client[MONGO_DB]["llm_usage"]
        app.state.failure_analyses_collection = mongo_client[MONGO_DB][
            "failure_analyses"
        ]
    else:
        app.state.mongo_client = None
        app.state.llm_usage_collection = None
        app.state.failure_analyses_collection = None

    app.state.redis = redis_client
    app.state.log_buffer = deque(maxlen=MAX_LOG_BUFFER)
    app.state.log_connections = set()
    app.state.metrics_stop_event = metrics_stop_event
    app.state.metrics_task = asyncio.create_task(
        metrics_poll_loop(app, redis_client, metrics_stop_event)
    )
    app.state.log_task = asyncio.create_task(
        log_subscriber_loop(app, redis_client, metrics_stop_event)
    )
    await append_log(app, "INFO", "backend", "BrowserGrid AI backend started")
    try:
        yield
    finally:
        metrics_stop_event.set()
        app.state.metrics_task.cancel()
        app.state.log_task.cancel()
        for task in (app.state.metrics_task, app.state.log_task):
            try:
                await task
            except asyncio.CancelledError:
                pass
        await redis_client.aclose()
        if mongo_client is not None:
            mongo_client.close()


app = FastAPI(title="BrowserGrid AI Backend", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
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

    try:
        payload = json.loads(body.decode("utf-8"))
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
async def healthcheck(request: Request) -> dict[str, Any]:
    redis_client: Redis = request.app.state.redis
    try:
        queue_depth = await redis_client.llen(QUEUE_NAME)
        active_workers = await count_active_workers(redis_client)
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Redis unavailable.",
        ) from exc

    return {
        "status": "ok",
        "queue_depth": queue_depth,
        "active_workers": active_workers,
    }


@app.post("/workflow/submit", status_code=status.HTTP_202_ACCEPTED)
async def submit_workflow(
    payload: WorkflowSubmitRequest,
    request: Request,
) -> dict[str, str]:
    redis_client: Redis = request.app.state.redis
    job_id = str(uuid4())

    if payload.workflow_type != "job_search":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported workflow_type.",
        )

    try:
        submitted_at = str(time.time())
        pipe = redis_client.pipeline(transaction=True)
        pipe.set(status_key(job_id), "queued")
        pipe.delete(error_key(job_id))
        pipe.delete(metrics_recorded_key(job_id))
        pipe.delete(job_result_key(job_id))
        pipe.hset(
            job_payload_key(job_id),
            mapping={
                "url": payload.url,
                "workflow_type": payload.workflow_type,
                "submitted_at": submitted_at,
            },
        )
        pipe.sadd(PENDING_WORKFLOWS_KEY, job_id)
        pipe.lpush(WORKFLOW_HISTORY_KEY, job_id)
        pipe.ltrim(WORKFLOW_HISTORY_KEY, 0, MAX_WORKFLOW_HISTORY - 1)
        pipe.lpush(QUEUE_NAME, job_id)
        await pipe.execute()
        WORKFLOWS_SUBMITTED_TOTAL.inc()
        await update_live_gauges(redis_client)
        await append_log(
            request.app,
            "INFO",
            "backend",
            f"Workflow queued for {payload.url}",
            job_id,
        )
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to submit workflow.",
        ) from exc

    return {
        "job_id": job_id,
        "status": "queued",
        "workflow_type": payload.workflow_type,
        "url": payload.url,
    }


@app.get("/workflow/{job_id}")
async def get_workflow_status(job_id: str, request: Request) -> dict[str, Any]:
    redis_client: Redis = request.app.state.redis

    try:
        current_status, error_message, payload_data, result_data, failure_raw = (
            await asyncio.gather(
                redis_client.get(status_key(job_id)),
                redis_client.get(error_key(job_id)),
                redis_client.hgetall(job_payload_key(job_id)),
                redis_client.hgetall(job_result_key(job_id)),
                redis_client.get(failure_analysis_key(job_id)),
            )
        )
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to fetch workflow status.",
        ) from exc

    if current_status is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found.",
        )

    await record_terminal_metrics(redis_client, job_id, current_status, request.app)
    await update_live_gauges(redis_client)

    submitted_at = payload_data.get("submitted_at")
    completed_at = payload_data.get("completed_at")
    duration = parse_duration_seconds(submitted_at, completed_at)
    if current_status in {"queued", "processing"}:
        duration = parse_duration_seconds(submitted_at, None)

    created_at = (
        datetime.fromtimestamp(float(submitted_at), tz=timezone.utc).isoformat()
        if submitted_at
        else None
    )
    completed_at_iso = (
        datetime.fromtimestamp(float(completed_at), tz=timezone.utc).isoformat()
        if completed_at
        else None
    )

    response: dict[str, Any] = {
        "job_id": job_id,
        "status": current_status,
        "url": payload_data.get("url", ""),
        "workflow_type": payload_data.get("workflow_type", "job_search"),
        "created_at": created_at,
        "completed_at": completed_at_iso,
        "duration_seconds": round(duration, 2) if duration is not None else None,
        "nodes": infer_nodes(current_status),
    }
    if error_message:
        response["error"] = error_message
    if result_data:
        page_content = result_data.get("page_content", "")
        response["result"] = {
            "page_title": result_data.get("page_title", ""),
            "page_content": page_content[:500] if page_content else "",
        }
    if failure_raw:
        try:
            response["failure_analysis"] = json.loads(failure_raw)
        except json.JSONDecodeError:
            pass
    elif request.app.state.failure_analyses_collection is not None:
        doc = await request.app.state.failure_analyses_collection.find_one(
            {"job_id": job_id}
        )
        if doc:
            doc.pop("_id", None)
            response["failure_analysis"] = doc
    return response


@app.get("/llm/usage/today")
async def llm_usage_today(request: Request) -> dict[str, Any]:
    collection = request.app.state.llm_usage_collection
    if collection is None:
        return {
            "total_calls": 0,
            "flash_calls": 0,
            "pro_calls": 0,
            "total_cost_usd": 0.0,
            "avg_latency_ms": 0,
        }

    start_of_day = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    cursor = collection.find({"created_at": {"$gte": start_of_day}})
    total_calls = 0
    flash_calls = 0
    pro_calls = 0
    total_cost = 0.0
    total_latency = 0
    async for doc in cursor:
        total_calls += 1
        route_tier = str(doc.get("route_tier", ""))
        if route_tier == "flash":
            flash_calls += 1
        elif route_tier == "pro":
            pro_calls += 1
        else:
            model = str(doc.get("model", "")).lower()
            task_type = str(doc.get("task_type", ""))
            complexity = str(doc.get("complexity", ""))
            is_pro = (
                task_type == "failure_analysis"
                or complexity == "high"
                or "highspeed" not in model
            )
            if is_pro:
                pro_calls += 1
            else:
                flash_calls += 1
        total_cost += float(doc.get("estimated_cost_usd", 0) or 0)
        total_latency += int(doc.get("latency_ms", 0) or 0)

    return {
        "total_calls": total_calls,
        "flash_calls": flash_calls,
        "pro_calls": pro_calls,
        "total_cost_usd": round(total_cost, 6),
        "avg_latency_ms": int(total_latency / total_calls) if total_calls else 0,
    }


@app.get("/workflows/all")
async def list_workflows(request: Request) -> list[dict[str, Any]]:
    redis_client: Redis = request.app.state.redis

    try:
        job_ids = await redis_client.lrange(WORKFLOW_HISTORY_KEY, 0, MAX_WORKFLOW_HISTORY - 1)
        workflows: list[dict[str, Any]] = []
        for job_id in job_ids:
            summary = await build_workflow_summary(redis_client, job_id)
            if summary is not None:
                workflows.append(summary)
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to fetch workflows.",
        ) from exc

    return workflows


@app.get("/workers")
async def list_workers(request: Request) -> list[dict[str, Any]]:
    redis_client: Redis = request.app.state.redis

    try:
        worker_ids = await redis_client.smembers(ACTIVE_WORKERS_KEY)
        workers: list[dict[str, Any]] = []
        for worker_id in sorted(worker_ids):
            heartbeat, stats = await asyncio.gather(
                redis_client.get(worker_heartbeat_key(worker_id)),
                redis_client.hgetall(worker_stats_key(worker_id)),
            )
            if not heartbeat:
                continue

            current_job = stats.get("current_job", "") or None
            workers.append(
                {
                    "worker_id": worker_id,
                    "status": "active",
                    "current_job": current_job if current_job else None,
                    "jobs_completed": int(stats.get("jobs_completed", "0") or 0),
                    "last_heartbeat": heartbeat,
                    "cpu_percent": float(stats.get("cpu_percent", "0") or 0),
                    "memory_percent": float(stats.get("memory_percent", "0") or 0),
                }
            )
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to fetch workers.",
        ) from exc

    return workers


@app.websocket("/ws/logs")
async def websocket_logs(websocket: WebSocket) -> None:
    await websocket.accept()
    app = websocket.app
    app.state.log_connections.add(websocket)
    try:
        for entry in list(app.state.log_buffer):
            await websocket.send_json(entry)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        app.state.log_connections.discard(websocket)
