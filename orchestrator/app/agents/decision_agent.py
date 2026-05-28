import logging
from typing import Any

from app.services.ai_gateway import generate_text

LOGGER = logging.getLogger("browsergrid.orchestrator.decision_agent")


async def decide_execution_strategy(state: dict[str, Any]) -> dict[str, Any]:
    memory_context = state.get("memory_context", "")
    url = state.get("url", "")
    job_id = state.get("job_id", "")

    prompt = (
        "You are a workflow decision agent. Choose the best browser execution strategy.\n"
        f"URL: {url}\n"
        f"Context from memory:\n{memory_context}\n"
        "Reply JSON only: "
        '{"strategy":"explore|use_cached_structure|retry_cautious",'
        '"use_session":true|false,"reason":"..."}'
    )

    llm = await generate_text(
        task_type="decision",
        prompt=prompt,
        complexity="low",
        job_id=job_id,
        trace_name="decision_agent",
    )

    strategy = "explore"
    use_session = False
    reason = llm.get("text", "")

    if llm.get("text"):
        try:
            import json
            import re

            match = re.search(r"\{.*\}", llm["text"], re.DOTALL)
            if match:
                parsed = json.loads(match.group())
                strategy = parsed.get("strategy", strategy)
                use_session = bool(parsed.get("use_session", False))
                reason = parsed.get("reason", reason)
        except Exception:
            LOGGER.warning("Failed to parse decision agent JSON")

    if state.get("page_knowledge"):
        strategy = "use_cached_structure"

    return {
        "execution_strategy": strategy,
        "use_session": use_session,
        "decision_reason": reason[:500],
    }
