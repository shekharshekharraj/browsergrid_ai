"""
AI Gateway routing configuration (mirrors orchestrator OpenRouter routing).
"""
import os

OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")
OPENROUTER_MODEL_FAST = os.getenv("OPENROUTER_MODEL_FAST", "openrouter/free")
AI_ROUTE_DECISION_LOW = os.getenv("AI_ROUTE_DECISION_LOW", "flash")
AI_ROUTE_ANALYSIS_HIGH = os.getenv("AI_ROUTE_ANALYSIS_HIGH", "pro")
AI_ROUTE_FAILURE = os.getenv("AI_ROUTE_FAILURE", "pro")
AI_ROUTE_EXTRACTION = os.getenv("AI_ROUTE_EXTRACTION", "flash")


def route_model(task_type: str, complexity: str = "low") -> str:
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
