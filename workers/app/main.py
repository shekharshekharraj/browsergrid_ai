"""
BrowserGrid AI — Worker Service
Playwright-powered worker that executes browser jobs from Redis.

Responsibilities:
- Consume jobs from the Redis queue
- Run Playwright browser steps and publish logs/results
- Emit heartbeat + metrics for fleet health and scaling signals
"""

import asyncio
import json
import logging
import os
import signal
import socket
import time
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path

import httpx
import psutil
from prometheus_client import Counter, Gauge, Histogram, start_http_server
from redis.asyncio import Redis
from redis.exceptions import RedisError

LOGGER = logging.getLogger("browsergrid.worker")

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
QUEUE_NAME = os.getenv("QUEUE_NAME", "task_queue")
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8001")
PROCESSING_JOBS_KEY = os.getenv("PROCESSING_JOBS_KEY", "processing_jobs")
ACTIVE_WORKERS_KEY = os.getenv("ACTIVE_WORKERS_KEY", "active_workers")
WORKER_HEARTBEAT_TTL_SECONDS = int(os.getenv("WORKER_HEARTBEAT_TTL_SECONDS", "30"))
WORKER_METRICS_PORT = int(os.getenv("WORKER_METRICS_PORT", "9000"))
WORKER_ID = os.getenv("WORKER_ID", socket.gethostname())
HEARTBEAT_FILE = Path(os.getenv("HEARTBEAT_FILE", "/tmp/worker_heartbeat"))
LOG_CHANNEL = os.getenv("LOG_CHANNEL", "browsergrid:logs")

JOBS_PICKED_TOTAL = Counter(
    "jobs_picked_total",
    "Total number of jobs picked from Redis.",
)
JOBS_COMPLETED_TOTAL = Counter(
    "jobs_completed_total",
    "Total number of jobs completed by the worker.",
)
JOBS_FAILED_TOTAL = Counter(
    "jobs_failed_total",
    "Total number of jobs that failed in the worker.",
)
BROWSER_LAUNCH_DURATION_SECONDS = Histogram(
    "browser_launch_duration_seconds",
    "Observed browser launch duration reported by the orchestrator.",
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10),
)
WORKER_HEARTBEAT_TIMESTAMP = Gauge(
    "worker_heartbeat_timestamp",
    "Unix timestamp of the latest worker heartbeat.",
)


def status_key(job_id: str) -> str:
    return f"job:{job_id}:status"


def error_key(job_id: str) -> str:
    return f"job:{job_id}:error"


def job_payload_key(job_id: str) -> str:
    return f"job:{job_id}:payload"


def worker_heartbeat_key(worker_id: str) -> str:
    return f"worker:{worker_id}:heartbeat"


def worker_stats_key(worker_id: str) -> str:
    return f"worker:{worker_id}:stats"


def job_result_key(job_id: str) -> str:
    return f"job:{job_id}:result"


async def publish_log(
    redis_client: Redis,
    level: str,
    message: str,
    job_id: str | None = None,
) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "service": "worker",
        "message": message,
        "job_id": job_id or "",
    }
    with suppress(RedisError):
        await redis_client.publish(LOG_CHANNEL, json.dumps(entry))


async def update_worker_stats(
    redis_client: Redis,
    *,
    current_job: str | None = None,
    increment_completed: bool = False,
) -> None:
    stats = await redis_client.hgetall(worker_stats_key(WORKER_ID))
    jobs_completed = int(stats.get("jobs_completed", "0") or 0)
    if increment_completed:
        jobs_completed += 1

    mapping: dict[str, str] = {
        "jobs_completed": str(jobs_completed),
        "cpu_percent": str(psutil.cpu_percent(interval=None)),
        "memory_percent": str(psutil.virtual_memory().percent),
    }
    if current_job is not None:
        mapping["current_job"] = current_job
    elif "current_job" in stats:
        mapping["current_job"] = ""

    with suppress(RedisError):
        await redis_client.hset(worker_stats_key(WORKER_ID), mapping=mapping)


async def connect_redis() -> Redis:
    redis_client = Redis.from_url(REDIS_URL, decode_responses=True)
    try:
        await redis_client.ping()
    except RedisError:
        await redis_client.aclose()
        raise
    return redis_client


async def emit_heartbeat(redis_client: Redis, stop_event: asyncio.Event) -> None:
    HEARTBEAT_FILE.parent.mkdir(parents=True, exist_ok=True)

    while not stop_event.is_set():
        heartbeat_timestamp = datetime.now(timezone.utc).isoformat()
        HEARTBEAT_FILE.write_text(heartbeat_timestamp, encoding="utf-8")
        WORKER_HEARTBEAT_TIMESTAMP.set(time.time())
        with suppress(RedisError):
            await redis_client.sadd(ACTIVE_WORKERS_KEY, WORKER_ID)
            await redis_client.set(
                worker_heartbeat_key(WORKER_ID),
                heartbeat_timestamp,
                ex=WORKER_HEARTBEAT_TTL_SECONDS,
            )
            await update_worker_stats(redis_client)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=5)
        except asyncio.TimeoutError:
            continue


async def fetch_job_payload(job_id: str, redis_client: Redis) -> dict[str, str]:
    payload = await redis_client.hgetall(job_payload_key(job_id))
    if not payload:
        raise RuntimeError(f"Missing job payload for {job_id}.")

    url = payload.get("url", "").strip()
    workflow_type = payload.get("workflow_type", "job_search")

    if not url:
        raise RuntimeError(f"Missing job url for {job_id}.")

    return {
        "url": url,
        "workflow_type": workflow_type,
    }


async def call_orchestrator(
    http_client: httpx.AsyncClient,
    job_id: str,
    payload: dict[str, str],
    resume: bool,
) -> dict[str, str]:
    response = await http_client.post(
        f"{ORCHESTRATOR_URL}/workflows/job_search/run",
        json={
            "job_id": job_id,
            "url": payload["url"],
            "workflow_type": payload["workflow_type"],
            "resume": resume,
        },
    )
    response.raise_for_status()
    return response.json()


async def handle_job(
    job_id: str,
    redis_client: Redis,
    http_client: httpx.AsyncClient,
    resume: bool = False,
) -> None:
    LOGGER.info("Processing job %s (resume=%s)", job_id, resume)
    JOBS_PICKED_TOTAL.inc()
    await publish_log(redis_client, "INFO", f"Picked job {job_id} (resume={resume})", job_id)

    try:
        payload = await fetch_job_payload(job_id, redis_client)
        pipe = redis_client.pipeline(transaction=True)
        pipe.sadd(PROCESSING_JOBS_KEY, job_id)
        pipe.set(status_key(job_id), "processing")
        pipe.delete(error_key(job_id))
        await pipe.execute()
        await update_worker_stats(redis_client, current_job=job_id)

        result = await call_orchestrator(http_client, job_id, payload, resume)
        final_status = result.get("status", "failed")
        final_error = result.get("error", "")
        browser_launch_duration = float(result.get("browser_launch_duration_seconds", 0.0) or 0.0)
        if browser_launch_duration > 0:
            BROWSER_LAUNCH_DURATION_SECONDS.observe(browser_launch_duration)

        result_mapping = {
            "page_title": str(result.get("page_title", "")),
            "page_content": str(result.get("page_content", ""))[:2000],
        }
        pipe = redis_client.pipeline(transaction=True)
        pipe.set(status_key(job_id), final_status)
        if final_error:
            pipe.set(error_key(job_id), final_error)
        else:
            pipe.delete(error_key(job_id))
        pipe.hset(job_result_key(job_id), mapping=result_mapping)
        pipe.srem(PROCESSING_JOBS_KEY, job_id)
        await pipe.execute()
        await update_worker_stats(redis_client, current_job="", increment_completed=final_status == "completed")

        if final_status == "completed":
            JOBS_COMPLETED_TOTAL.inc()
            await publish_log(redis_client, "INFO", f"Job {job_id} completed", job_id)
        else:
            JOBS_FAILED_TOTAL.inc()
            await publish_log(
                redis_client,
                "ERROR",
                f"Job {job_id} failed: {final_error}",
                job_id,
            )
        LOGGER.info("Finished job %s with status %s", job_id, final_status)
    except Exception as exc:
        LOGGER.exception("Job %s failed", job_id)
        JOBS_FAILED_TOTAL.inc()
        await publish_log(redis_client, "ERROR", f"Job {job_id} exception: {exc}", job_id)
        with suppress(RedisError):
            pipe = redis_client.pipeline(transaction=True)
            pipe.set(status_key(job_id), "failed")
            pipe.set(error_key(job_id), str(exc))
            pipe.srem(PROCESSING_JOBS_KEY, job_id)
            await pipe.execute()
            await update_worker_stats(redis_client, current_job="")


async def resume_inflight_jobs(
    redis_client: Redis,
    http_client: httpx.AsyncClient,
) -> None:
    inflight_job_ids = await redis_client.smembers(PROCESSING_JOBS_KEY)
    for job_id in sorted(inflight_job_ids):
        current_status = await redis_client.get(status_key(job_id))
        if current_status in {"completed", "failed"}:
            await redis_client.srem(PROCESSING_JOBS_KEY, job_id)
            continue

        LOGGER.info("Resuming checkpointed job %s", job_id)
        await handle_job(job_id, redis_client, http_client, resume=True)


async def worker_loop(
    redis_client: Redis,
    http_client: httpx.AsyncClient,
    shutdown_event: asyncio.Event,
) -> None:
    while not shutdown_event.is_set():
        try:
            queue_item = await redis_client.brpop(QUEUE_NAME, timeout=5)
        except RedisError:
            LOGGER.exception("Redis queue read failed.")
            raise

        if queue_item is None:
            continue

        _, job_id = queue_item
        await handle_job(job_id, redis_client, http_client)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    start_http_server(WORKER_METRICS_PORT)

    shutdown_event = asyncio.Event()
    heartbeat_stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    for current_signal in (signal.SIGINT, signal.SIGTERM):
        with suppress(NotImplementedError):
            loop.add_signal_handler(current_signal, shutdown_event.set)

    redis_client = await connect_redis()
    http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(120.0, connect=10.0),
    )
    await redis_client.sadd(ACTIVE_WORKERS_KEY, WORKER_ID)
    heartbeat_task = asyncio.create_task(emit_heartbeat(redis_client, heartbeat_stop_event))

    try:
        await resume_inflight_jobs(redis_client, http_client)
        await worker_loop(redis_client, http_client, shutdown_event)
    finally:
        heartbeat_stop_event.set()
        with suppress(asyncio.CancelledError):
            await heartbeat_task
        with suppress(RedisError):
            await redis_client.srem(ACTIVE_WORKERS_KEY, WORKER_ID)
            await redis_client.delete(worker_heartbeat_key(WORKER_ID))
        await redis_client.aclose()
        await http_client.aclose()


if __name__ == "__main__":
    asyncio.run(main())
