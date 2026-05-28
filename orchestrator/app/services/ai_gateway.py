import logging
import os
import time
from typing import Any

import httpx

LOGGER = logging.getLogger("browsergrid.orchestrator.ai_gateway")

# OpenRouter OpenAI-compatible API — https://openrouter.ai/docs
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = os.getenv(
    "OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"
).rstrip("/")
# Free models: https://openrouter.ai/collections/free-models
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")
OPENROUTER_MODEL_FAST = os.getenv("OPENROUTER_MODEL_FAST", "openrouter/free")
OPENROUTER_TIMEOUT_SECONDS = float(os.getenv("OPENROUTER_TIMEOUT_SECONDS", "120"))
OPENROUTER_APP_NAME = os.getenv("OPENROUTER_APP_NAME", "BrowserGrid")
OPENROUTER_APP_URL = os.getenv("OPENROUTER_APP_URL", "http://localhost:3000")

AI_ROUTE_DECISION_LOW = os.getenv("AI_ROUTE_DECISION_LOW", "flash")
AI_ROUTE_ANALYSIS_HIGH = os.getenv("AI_ROUTE_ANALYSIS_HIGH", "pro")
AI_ROUTE_FAILURE = os.getenv("AI_ROUTE_FAILURE", "pro")
AI_ROUTE_EXTRACTION = os.getenv("AI_ROUTE_EXTRACTION", "flash")

_mongo_collection = None


def set_llm_usage_collection(collection) -> None:
    global _mongo_collection
    _mongo_collection = collection


def route_model(task_type: str, complexity: str = "low") -> str:
    """Route to a capable free model or a lighter free model."""
    use_fast = False
    if task_type == "failure_analysis":
        use_fast = AI_ROUTE_FAILURE != "pro"
    elif task_type == "analysis" and complexity == "high":
        use_fast = AI_ROUTE_ANALYSIS_HIGH != "pro"
    elif task_type == "decision" and complexity == "low":
        use_fast = AI_ROUTE_DECISION_LOW == "flash"
    elif task_type == "extraction":
        use_fast = AI_ROUTE_EXTRACTION == "flash"
    else:
        use_fast = complexity == "low"

    return OPENROUTER_MODEL_FAST if use_fast else OPENROUTER_MODEL


def _estimate_cost(_model: str, input_tokens: int, output_tokens: int) -> float:
    # Free OpenRouter models — no charge; keep field for dashboard compatibility.
    return 0.0


def _openrouter_headers() -> dict[str, str]:
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
    }
    if OPENROUTER_APP_URL:
        headers["HTTP-Referer"] = OPENROUTER_APP_URL
    if OPENROUTER_APP_NAME:
        headers["X-Title"] = OPENROUTER_APP_NAME
    return headers


async def _call_openrouter(model: str, prompt: str) -> dict[str, Any]:
    url = f"{OPENROUTER_BASE_URL}/chat/completions"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
    }
    async with httpx.AsyncClient(timeout=OPENROUTER_TIMEOUT_SECONDS) as client:
        response = await client.post(
            url, headers=_openrouter_headers(), json=payload
        )
        response.raise_for_status()
        data = response.json()
        choice = (data.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        text = message.get("content", "") or ""
        usage = data.get("usage") or {}
        resolved = data.get("model") or model
        return {
            "text": text,
            "model": resolved,
            "routed_via": f"openrouter/{resolved}",
            "input_tokens": int(usage.get("prompt_tokens", len(prompt) // 4)),
            "output_tokens": int(usage.get("completion_tokens", len(text) // 4)),
            "provider": "openrouter",
        }


async def generate_text(
    *,
    task_type: str,
    prompt: str,
    complexity: str = "low",
    job_id: str | None = None,
    trace_name: str | None = None,
) -> dict[str, Any]:
    from app.services.langfuse_client import trace_generation

    if not OPENROUTER_API_KEY:
        return {
            "text": "",
            "model": "",
            "latency_ms": 0,
            "error": (
                "OPENROUTER_API_KEY not set — create a free key at "
                "https://openrouter.ai/keys"
            ),
        }

    model = route_model(task_type, complexity)
    route_tier = "flash" if model == OPENROUTER_MODEL_FAST else "pro"
    started = time.perf_counter()
    text = ""
    error = ""
    routed_via = ""
    provider = ""
    input_tokens = 0
    output_tokens = 0
    resolved_model = model

    try:
        result = await _call_openrouter(model, prompt)
        text = result["text"]
        resolved_model = result["model"]
        routed_via = result.get("routed_via", "")
        provider = result.get("provider", "")
        input_tokens = result["input_tokens"]
        output_tokens = result["output_tokens"]
    except Exception as exc:
        LOGGER.exception("OpenRouter call failed for task %s", task_type)
        error = str(exc)

    latency_ms = int((time.perf_counter() - started) * 1000)
    cost = _estimate_cost(resolved_model, input_tokens, output_tokens)

    trace_generation(
        name=trace_name or task_type,
        model=resolved_model,
        input_text=prompt,
        output_text=text,
        latency_ms=latency_ms,
        job_id=job_id,
        metadata={
            "task_type": task_type,
            "complexity": complexity,
            "provider": provider,
            "routed_via": routed_via,
            "route_tier": route_tier,
        },
    )

    if _mongo_collection is not None:
        try:
            from datetime import datetime, timezone

            await _mongo_collection.insert_one(
                {
                    "job_id": job_id or "",
                    "task_type": task_type,
                    "model": resolved_model,
                    "complexity": complexity,
                    "route_tier": route_tier,
                    "provider": provider,
                    "routed_via": routed_via,
                    "latency_ms": latency_ms,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "estimated_cost_usd": cost,
                    "created_at": datetime.now(timezone.utc),
                }
            )
        except Exception:
            LOGGER.warning("Failed to record llm_usage", exc_info=True)

    return {
        "text": text,
        "model": resolved_model,
        "latency_ms": latency_ms,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "estimated_cost_usd": cost,
        "routed_via": routed_via,
        "provider": provider,
        "error": error,
    }
