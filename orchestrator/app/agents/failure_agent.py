import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

from app.services.ai_gateway import generate_text

LOGGER = logging.getLogger("browsergrid.orchestrator.failure_agent")

FAILURE_ANALYSIS_CHANNEL = os.getenv("FAILURE_ANALYSIS_CHANNEL", "browsergrid:failure_analysis")

_mongo_collection = None
_redis_client = None


def configure_failure_agent(mongo_collection, redis_client) -> None:
    global _mongo_collection, _redis_client
    _mongo_collection = mongo_collection
    _redis_client = redis_client


async def _collect_logs(job_id: str, limit: int = 50) -> list[str]:
    if _redis_client is None:
        return []
    lines: list[str] = []
    try:
        raw_entries = await _redis_client.lrange(f"job:{job_id}:logs", 0, limit - 1)
        for entry in raw_entries:
            try:
                payload = json.loads(entry)
                lines.append(payload.get("message", str(payload)))
            except json.JSONDecodeError:
                lines.append(str(entry))
    except Exception:
        pass
    return lines[-limit:]


async def analyze_failure(job_id: str, error_message: str, logs: list[str] | None = None) -> dict[str, Any]:
    log_lines = logs or await _collect_logs(job_id)
    prompt = (
        "You are an expert at debugging browser automation failures. Analyze this failure "
        "and provide JSON only:\n"
        '{"root_cause":"one sentence","what_happened":"2-3 sentences",'
        '"suggested_fix":"actionable steps","confidence_score":0-100}\n'
        f"Job ID: {job_id}\n"
        f"Error: {error_message}\n"
        f"Recent logs:\n" + "\n".join(log_lines[-50:])
    )

    llm = await generate_text(
        task_type="failure_analysis",
        prompt=prompt,
        complexity="high",
        job_id=job_id,
        trace_name="failure_agent",
    )

    analysis = {
        "job_id": job_id,
        "root_cause": error_message or "Unknown failure",
        "what_happened": "The workflow failed during browser automation.",
        "suggested_fix": "Retry the workflow and verify the target URL is reachable.",
        "confidence_score": 50,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
    }

    if llm.get("text"):
        try:
            import re

            match = re.search(r"\{.*\}", llm["text"], re.DOTALL)
            if match:
                parsed = json.loads(match.group())
                analysis.update(
                    {
                        "root_cause": parsed.get("root_cause", analysis["root_cause"]),
                        "what_happened": parsed.get("what_happened", analysis["what_happened"]),
                        "suggested_fix": parsed.get("suggested_fix", analysis["suggested_fix"]),
                        "confidence_score": int(parsed.get("confidence_score", 50)),
                    }
                )
        except Exception:
            LOGGER.warning("Failed to parse failure analysis JSON")

    if _mongo_collection is not None:
        try:
            await _mongo_collection.update_one(
                {"job_id": job_id},
                {"$set": analysis},
                upsert=True,
            )
        except Exception:
            LOGGER.warning("Failed to store failure analysis in MongoDB", exc_info=True)

    if _redis_client is not None:
        try:
            await _redis_client.set(f"job:{job_id}:failure_analysis", json.dumps(analysis))
            await _redis_client.publish(FAILURE_ANALYSIS_CHANNEL, json.dumps(analysis))
        except Exception:
            LOGGER.warning("Failed to publish failure analysis", exc_info=True)

    return analysis


def schedule_failure_analysis(job_id: str, error_message: str) -> None:
    asyncio.create_task(analyze_failure(job_id, error_message))
