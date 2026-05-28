# Agents (How the AI layer works)

## Overview
BrowserGrid AI’s Phase 2 layer uses multiple agents, routed by a LangGraph orchestration graph. The goal is to keep cheap steps cheap, and only invoke more capable reasoning when necessary.

## Agent roles

### Decision agent
Chooses an execution strategy based on:
- workflow type,
- complexity,
- memory/context hints,
- and failure history.

### Browser agent
Produces an action plan and drives browser execution via workers. Typical responsibilities:
- plan steps and required page interactions,
- request extraction targets,
- adapt when pages change.

### Failure analysis agent
When a run fails, generates a human-readable explanation and suggested remediation:
- likely root cause,
- what was attempted,
- what to change next time (selectors, waits, navigation path, etc.).

## Memory integration
Before execution, the graph queries the memory service for:
- similar workflows,
- page knowledge,
- and execution context.

After execution, the graph stores new useful knowledge back into Weaviate to improve future runs.

## LLM gateway
All agent LLM calls go through a single gateway function (`generate_text`) so providers/models can be swapped via environment variables (eg OpenRouter routing).

