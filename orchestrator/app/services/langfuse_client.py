import logging
import os
from typing import Any

LOGGER = logging.getLogger("browsergrid.orchestrator.langfuse")

LANGFUSE_SECRET_KEY = os.getenv("LANGFUSE_SECRET_KEY", "")
LANGFUSE_PUBLIC_KEY = os.getenv("LANGFUSE_PUBLIC_KEY", "")
LANGFUSE_HOST = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

_langfuse = None


def get_langfuse():
    global _langfuse
    if _langfuse is not None:
        return _langfuse
    if not LANGFUSE_SECRET_KEY or not LANGFUSE_PUBLIC_KEY:
        return None
    try:
        from langfuse import Langfuse

        _langfuse = Langfuse(
            secret_key=LANGFUSE_SECRET_KEY,
            public_key=LANGFUSE_PUBLIC_KEY,
            host=LANGFUSE_HOST,
        )
        return _langfuse
    except Exception as exc:
        LOGGER.warning("Langfuse unavailable: %s", exc)
        return None


def trace_generation(
    *,
    name: str,
    model: str,
    input_text: str,
    output_text: str,
    latency_ms: int,
    job_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    client = get_langfuse()
    if client is None:
        return
    try:
        trace = client.trace(name=name, metadata={"job_id": job_id, **(metadata or {})})
        trace.generation(
            name=name,
            model=model,
            input=input_text,
            output=output_text,
            metadata={"latency_ms": latency_ms, **(metadata or {})},
        )
    except Exception:
        LOGGER.warning("Langfuse trace failed", exc_info=True)
