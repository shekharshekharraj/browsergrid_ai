# Architecture (Deep Dive)

## Overview
BrowserGrid AI is a distributed browser automation platform that combines:
- a queue-driven execution layer (Redis + workers),
- an agentic orchestration layer (LangGraph orchestrator),
- durable state and results storage (PostgreSQL checkpoints + MongoDB results),
- and long-term memory (Weaviate) for learning across runs.

The system is designed so workflows are **scalable**, **observable**, and **recoverable**.

## Core services

### Frontend (React Dashboard)
- Submits workflows and shows workflow history and details
- Streams logs and shows high-level platform state

### Backend (FastAPI API)
- Accepts workflow submission and status queries
- Streams logs to the UI
- Exposes metrics and usage endpoints

### Redis
- Queue transport for tasks
- Heartbeat tracking for workers
- Pub/Sub channel for log streaming

### Orchestrator (FastAPI + LangGraph)
- Runs the Phase 2 graph
- Calls the LLM gateway
- Coordinates browser agent execution
- Records checkpoints to PostgreSQL

### Workers (Playwright)
- Execute browser steps (navigate, extract, click, fill, etc.)
- Publish logs and results

### Memory service (FastAPI)
- Wraps Weaviate with a stable API
- Provides:
  - similar workflow retrieval,
  - page knowledge retrieval,
  - context assembly for agent runs

## Data stores

### MongoDB Atlas (results + usage)
- Workflow outputs and detailed run results
- Session documents for browser sessions
- LLM usage documents (latency, tokens, provider, model)

### PostgreSQL (checkpoints)
- Durable LangGraph checkpoints
- Enables resumability and crash recovery for long workflows

### Weaviate (memory)
- Stores vectors and structured documents for:
  - `WorkflowMemory`
  - `PageKnowledge`

## Runtime flow (high-level)
1. User submits workflow from the dashboard.
2. Backend enqueues work into Redis.
3. Orchestrator consumes the job and runs the LangGraph.
4. Graph retrieves relevant memory context (Weaviate via memory service).
5. Decision agent routes to an execution plan.
6. Browser agent drives workers to interact with real websites.
7. Validation node checks for successful output.
8. Memory store persists new knowledge to Weaviate.
9. Results and usage are recorded to MongoDB.
10. Metrics are exported to Prometheus; dashboards in Grafana; optional Langfuse traces.

## Reliability and scaling principles
- **Queue-driven scaling**: workers scale with queue depth (Compose: manual; Kubernetes: KEDA).
- **Checkpointing**: orchestrator persists checkpoints to PostgreSQL to resume or replay.
- **Observability-first**: metrics, logs, and traces are designed into the flow.

