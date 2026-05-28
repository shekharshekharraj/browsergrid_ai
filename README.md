# BrowserGrid AI

> Cloud-native distributed browser infrastructure platform that orchestrates  
> AI-controlled browsers to automate internet workflows at scale.

![CI](https://github.com/your-username/browsergrid-ai/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green?logo=fastapi)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker)
![LangGraph](https://img.shields.io/badge/LangGraph-Orchestration-orange)
![OpenRouter](https://img.shields.io/badge/LLM-OpenRouter-purple)

---

## Overview

BrowserGrid AI is a **production-grade distributed system** that combines browser automation at scale with an AI intelligence layer. It is designed around three principles:

- **Queue-driven execution** — workflows are decoupled from execution, enabling horizontal scaling and burst absorption.
- **Agentic orchestration** — LangGraph graphs drive multi-step browser automation using free/paid LLMs via OpenRouter.
- **Observability-first** — every layer emits structured logs, Prometheus metrics, and optional LLM traces via Langfuse.

The platform ships as **Docker-first microservices**: each service has its own `Dockerfile`, and the entire system stands up with a single `docker compose up --build`. The same service boundaries map cleanly to Kubernetes `Deployments` and `StatefulSets` for production.

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                      User / Client                       │
└────────────────────────┬────────────────────────────────┘
                         │  HTTP / WebSocket
┌────────────────────────▼────────────────────────────────┐
│              React Dashboard  (port 3000)                │
│       Workflows · Workers · Logs · LLM Usage             │
└────────────────────────┬────────────────────────────────┘
                         │  REST
┌────────────────────────▼────────────────────────────────┐
│            FastAPI Backend  (port 8000)                  │
│   Submit workflows · Stream logs · Expose metrics        │
└────────────────────────┬────────────────────────────────┘
                         │  LPUSH → Redis Queue
          ┌──────────────┴──────────────┐
          │                             │
┌─────────▼──────────┐       ┌──────────▼──────────┐
│  LangGraph         │       │  Playwright Workers   │
│  Orchestrator      │       │  (port 9000 metrics)  │
│  (port 8001)       │       │                       │
│  · decision agent  │       │  · navigate           │
│  · browser agent   │       │  · extract            │
│  · failure agent   │       │  · click / fill       │
└──┬──────────┬──────┘       └──────────┬────────────┘
   │          │                         │
   │          │                         │
┌──▼───┐  ┌───▼──────────┐     ┌────────▼────────────┐
│Weav- │  │  PostgreSQL  │     │   MongoDB Atlas      │
│iate  │  │  Checkpoints │     │   Results · Sessions │
│Mem.  │  │              │     │   LLM Usage          │
└──────┘  └──────────────┘     └─────────────────────┘
   ▲
┌──┴──────────────────┐
│  Memory Service     │
│  (port 8082)        │
│  WorkflowMemory     │
│  PageKnowledge      │
└─────────────────────┘

Supporting layer:
  Prometheus (9090) → Grafana (3001)
  Langfuse (optional, cloud) → LLM traces
```

---

## Microservices Breakdown

Each service is independently deployable and independently scalable.

| Service | Port | Language | Role |
|---------|------|----------|------|
| **frontend** | 3000 | React (Nginx) | Dashboard UI |
| **backend** | 8000 | Python / FastAPI | API, queue producer, WebSocket logs |
| **orchestrator** | 8001 | Python / FastAPI + LangGraph | Graph execution, AI agents |
| **workers** | 9000 (metrics) | Python / Playwright | Browser job execution |
| **memory** | 8082 | Python / FastAPI | Weaviate wrapper, context retrieval |
| **weaviate** | 8080 | Go | Vector memory store |
| **redis** | 6379 | Redis | Task queue + pub/sub logs |
| **postgres** | 5432 | Postgres | LangGraph durable checkpoints |
| **prometheus** | 9090 | Prometheus | Metrics scraping |
| **grafana** | 3001 | Grafana | Dashboards |

---

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| UI | React 18 + Vite + Tailwind | Fast, component-based dashboard |
| API | FastAPI + Pydantic | High-performance async API with validation |
| Queue | Redis 7 | Simple, low-latency queue + pub/sub for logs |
| Orchestration | LangGraph | Stateful, resumable agentic graphs |
| Browser automation | Playwright | Real browser control across Chromium/Firefox |
| LLM gateway | OpenRouter | Single OpenAI-compatible API, free model routing |
| Vector memory | Weaviate | Semantic search for workflow/page knowledge |
| Results store | MongoDB Atlas | Flexible document store; no schema migrations |
| Checkpoints | PostgreSQL | Transactional, durable LangGraph state |
| Observability | Prometheus + Grafana | Metrics, alerts, and dashboards |
| LLM tracing | Langfuse (optional) | Generation traces, latency, cost tracking |
| Containerisation | Docker + Compose | Reproducible, portable microservice packaging |

---

## Features

### Phase 1 — Distributed Browser Infrastructure
- Stateless FastAPI backend with Redis-backed queue
- Real-time WebSocket log streaming to the dashboard
- Playwright worker fleet with heartbeat monitoring
- Per-workflow status tracking (queued → processing → complete/failed)
- Prometheus metrics: queue depth, worker count, workflow durations
- Grafana dashboards: worker health and workflow overview

### Phase 2 — AI Intelligence Layer
- LangGraph graph: `memory_check → decision → browser_agent → validation → memory_store`
- Multi-agent strategy: decision agent, browser agent, failure analysis agent
- Weaviate-backed memory for similar workflow retrieval and page knowledge
- LLM usage tracking: tokens, latency, cost, provider stored in MongoDB
- Failure analysis with root-cause explanation stored per job
- Configurable LLM routing (fast vs. capable) via environment variables
- Optional Langfuse tracing for LLM generation observability
- Legacy Playwright fallback if LLM/agent path fails (`USE_LEGACY_FALLBACK=true`)

---

## Scaling to Millions of Users

This system is architected to scale horizontally at every layer. Below is how each layer handles scale-out:

### 1. API layer (Backend)
- Stateless FastAPI service — spin up N replicas behind a load balancer (Nginx, AWS ALB, etc.)
- No session state; all state lives in Redis or MongoDB

### 2. Queue layer (Redis)
- Absorbs request bursts and decouples submission rate from execution rate
- Queue depth is the primary autoscaling signal for the worker fleet
- For very high throughput (100k+ workflows/day), Redis Cluster or a managed Redis (ElastiCache, Upstash) can replace the single-instance setup

### 3. Orchestration layer (Orchestrator)
- Stateless FastAPI service — horizontally scalable
- Workflow state is persisted to Postgres checkpoints: any replica can resume any graph
- Graph execution is async; each orchestrator replica can handle multiple concurrent graphs

### 4. Execution layer (Workers) — primary scale lever
- Workers are purely stateless consumers of the Redis queue
- Scale replicas horizontally to add browser concurrency
- **Kubernetes autoscaling**: KEDA scales workers from Redis queue length automatically (see `docs/kubernetes-architecture.md`)
- Browser sessions are tracked in MongoDB so crashed workers don't orphan sessions

### 5. Data layer
| Store | Scale strategy |
|-------|---------------|
| MongoDB Atlas | Horizontal sharding, indexes on `job_id`, TTL policies for usage logs |
| PostgreSQL | Vertical + read replicas; checkpoint rotation policy to control table growth |
| Weaviate | Horizontal scaling as a separate stateful tier; optional managed Weaviate Cloud |
| Redis | Redis Cluster or managed tier for queue at >100k events/day |

### 6. LLM layer
- OpenRouter routes to whichever free/paid model has capacity
- Model routing is configurable without code changes (`OPENROUTER_MODEL` / `OPENROUTER_MODEL_FAST`)
- For high-volume production, add a paid OpenRouter balance or BYOK (Bring Your Own Key) to remove rate limits

### In numbers (rough estimates)
| Deployment | Workers | Workflows/day |
|-----------|---------|--------------|
| Single Compose node | 1 | ~200–500 |
| 10-worker cluster | 10 | ~2,000–5,000 |
| Kubernetes (KEDA, 50 workers) | 50 | ~50,000+ |
| Kubernetes (KEDA, 500 workers) | 500 | ~500,000+ |

---

## Project Structure

```
browsergrid-ai/
├── backend/                        # FastAPI backend (API, logs, metrics)
│   ├── app/
│   │   ├── main.py                 # HTTP + WebSocket API
│   │   └── services/
│   │       └── ai_gateway.py       # Model routing config
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── orchestrator/                   # LangGraph orchestration service
│   ├── app/
│   │   ├── main.py                 # Graph runner + orchestrator API
│   │   ├── graphs/
│   │   │   └── job_search_graph.py # Phase 2 LangGraph definition
│   │   ├── nodes/                  # memory_check, decision, browser_agent,
│   │   │                           # validation, memory_store + legacy nodes
│   │   ├── agents/                 # decision / browser / failure agents
│   │   ├── services/               # ai_gateway.py + langfuse_client.py
│   │   ├── browser/                # Session tracking
│   │   └── memory_client.py        # Client for memory service
│   ├── Dockerfile
│   └── requirements.txt
├── workers/                        # Playwright worker (queue consumer)
│   ├── app/
│   │   ├── main.py                 # Redis consumer + browser executor
│   │   └── browser/
│   │       └── session.py          # Session persistence
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── memory/                         # Weaviate memory service
│   ├── app/
│   │   ├── main.py                 # Memory HTTP API
│   │   ├── client.py               # Weaviate client + collection setup
│   │   ├── collections/            # WorkflowMemory + PageKnowledge schemas
│   │   └── retrieval/              # Context builder for agent runs
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                       # React dashboard → served by Nginx
│   ├── src/
│   │   ├── pages/                  # Dashboard · Workflows · Workers · Logs
│   │   ├── components/             # Layout · Workflow · Dashboard · Logs
│   │   ├── api/                    # Typed API clients
│   │   ├── hooks/                  # Data fetching + WebSocket hooks
│   │   ├── store/                  # Global state (Zustand)
│   │   └── types/                  # Shared TypeScript types
│   ├── nginx.conf
│   ├── Dockerfile
│   └── package.json
├── infra/
│   └── postgres/init.sql           # Postgres schema init (Compose)
├── monitoring/
│   ├── prometheus/prometheus.yml
│   └── grafana/
│       ├── provisioning/           # Auto-provision datasource + dashboards
│       └── dashboards/             # worker_health.json · workflow_overview.json
├── docs/
│   ├── architecture.md             # Deep system design
│   ├── api-reference.md            # All HTTP endpoints
│   ├── agents.md                   # How AI agents work
│   ├── deployment.md               # Deployment guide
│   └── kubernetes-architecture.md  # K8s + KEDA design doc
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Getting Started

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (WSL2 backend on Windows)
- A free [MongoDB Atlas](https://www.mongodb.com/atlas) cluster
- A free [OpenRouter](https://openrouter.ai/keys) API key

### 1. Configure environment

```powershell
Copy-Item .env.example .env
```

Open `.env` and set these **required** values:

| Variable | Description |
|----------|-------------|
| `MONGO_URL` | MongoDB Atlas connection string |
| `OPENROUTER_API_KEY` | OpenRouter API key (free tier works) |

Recommended (change from defaults for shared environments):

| Variable | Default |
|----------|---------|
| `POSTGRES_PASSWORD` | `admin123` |
| `GRAFANA_ADMIN_PASSWORD` | `admin123` |

### 2. Start the full platform

```bash
docker compose up -d --build
```

All services start and health-check automatically. Workers wait for the orchestrator; orchestrator waits for Redis and Postgres.

### 3. Open the platform

| Service | URL |
|---------|-----|
| Dashboard | http://localhost:3000 |
| Backend API | http://localhost:8000/health |
| Orchestrator | http://localhost:8001/health |
| Memory service | http://localhost:8082/health |
| Grafana | http://localhost:3001 |
| Prometheus | http://localhost:9090 |

### 4. Submit your first workflow

Open the **Dashboard** → click **New Workflow** → enter a URL and workflow type → submit.

Watch logs in real-time on the Logs page, or tail the orchestrator:

```bash
docker logs -f browsergrid-ai-orchestrator-1
```

### 5. Scale workers locally

```bash
docker compose up -d --scale worker=4
```

---

## Environment Variables

Full reference in `.env.example`. Key variables:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `MONGO_URL` | Yes | — | MongoDB Atlas connection string |
| `OPENROUTER_API_KEY` | Yes | — | OpenRouter API key |
| `OPENROUTER_MODEL` | No | `openrouter/free` | Primary LLM model |
| `OPENROUTER_MODEL_FAST` | No | `openrouter/free` | Fast/cheap routing tier |
| `POSTGRES_PASSWORD` | No | `admin123` | Postgres password |
| `GRAFANA_ADMIN_PASSWORD` | No | `admin123` | Grafana admin password |
| `LANGFUSE_SECRET_KEY` | No | — | Langfuse tracing (optional) |
| `LANGFUSE_PUBLIC_KEY` | No | — | Langfuse tracing (optional) |
| `USE_LEGACY_FALLBACK` | No | `true` | Fall back to Playwright if LLM fails |

---

## API Reference

All responses follow a consistent envelope:

```json
{
  "success": true,
  "data": { },
  "error": null,
  "timestamp": "2026-05-28T12:00:00Z"
}
```

Full endpoint docs: [`docs/api-reference.md`](docs/api-reference.md)

Quick reference:

| Method | Endpoint | Service | Description |
|--------|----------|---------|-------------|
| GET | `/health` | backend / orchestrator / memory | Health check |
| POST | `/workflow/submit` | backend | Submit a workflow |
| GET | `/workflow/{id}` | backend | Workflow status + result |
| GET | `/workflows/all` | backend | All workflows |
| GET | `/workers` | backend | Active workers |
| WS | `/ws/logs` | backend | Real-time log stream |
| GET | `/llm/usage/today` | backend | LLM usage stats for today |
| POST | `/workflows/job_search/run` | orchestrator | Trigger graph execution |
| GET | `/memory/context` | memory | Context for a URL |

---

## Observability

| Tool | URL | What it shows |
|------|-----|---------------|
| Grafana | http://localhost:3001 | Workflow throughput, queue depth, worker health |
| Prometheus | http://localhost:9090 | Raw metrics for all services |
| Dashboard (LLM panel) | http://localhost:3000 | Token usage, cost, latency per day |
| Langfuse (optional) | cloud.langfuse.com | Per-call LLM traces, latency, errors |

Metrics tracked per service:

- **Backend**: `workflows_submitted_total`, `workflows_completed_total`, `workflow_duration_seconds`, `active_workers_count`, `redis_queue_depth`
- **Orchestrator**: `graph_executions_total`, `graph_node_duration_seconds`, `graph_failures_total`, `checkpoint_saves_total`
- **Workers**: `jobs_picked_total`, `jobs_completed_total`, `jobs_failed_total`, `browser_launch_duration_seconds`

---

## System Design Decisions

1. **Redis over Kafka** — Redis provides simple, low-overhead queue + pub/sub for log streaming. Kafka adds operational complexity not justified for the current workflow semantics; can be swapped later via the queue abstraction layer.

2. **LangGraph for orchestration** — Gives a declarative, testable graph of states and nodes. Native support for checkpointing, branching, and retries maps directly to long-running browser workflows that need to resume after failure.

3. **Polyglot persistence (Postgres + MongoDB)** — Postgres provides ACID checkpoints for LangGraph (structured, append-mostly, fits a relational model). MongoDB stores workflow results and usage records which are document-shaped, schema-flexible, and query-primarily by `job_id`.

4. **KEDA autoscaling** — Queue-driven workloads are a natural fit for event-driven scaling. KEDA scales the worker fleet from Redis queue depth with zero idle cost (scale to zero). Documented in `docs/kubernetes-architecture.md`.

5. **OpenRouter as LLM gateway** — A single OpenAI-compatible endpoint to route across models and providers without code changes. Enables free-model experimentation, paid-model fallback, and cost routing from environment config.

---

## CI / CD

The repository uses **GitHub Actions** (`.github/workflows/ci.yml`) to run the following pipeline on every push and pull request to `main` or `develop`:

| Job | What it does |
|-----|-------------|
| **Lint Python** (matrix: backend / orchestrator / workers / memory) | Runs `flake8` with the project's line-length and ignore rules |
| **Test Backend** | Installs deps, runs `pytest tests/` in `backend/` |
| **Test Workers** | Installs deps, runs `pytest tests/` in `workers/` |
| **Lint Frontend** | `npm ci` + `npm run lint` (ESLint) in `frontend/` |
| **Docker Build** (matrix: all 5 services) | Builds each service's `Dockerfile` to catch image-level errors early |

All jobs must pass before a PR can be merged. The pipeline is intentionally lightweight — it validates code quality and build integrity without requiring external services (no Redis, Mongo, or Playwright in CI).

A CD pipeline (push built images to a registry and deploy) can be added to `.github/workflows/deploy.yml` using the same service matrix.

## Kubernetes Architecture

The system is designed to run on Kubernetes with KEDA autoscaling. See [`docs/kubernetes-architecture.md`](docs/kubernetes-architecture.md) for the full design including Deployments, StatefulSets, KEDA `ScaledObjects`, Ingress, and secrets strategy.

---

## Security Notes

- `.env` is git-ignored — never commit it.
- Rotate `OPENROUTER_API_KEY` and `MONGO_URL` immediately if exposed.
- Change Postgres and Grafana passwords from their defaults before running in any shared environment.
- All FastAPI services expose `/metrics` publicly — add network-level access control in production.

---

## Documentation

| Doc | Description |
|-----|-------------|
| [`docs/architecture.md`](docs/architecture.md) | Deep system design and runtime flow |
| [`docs/api-reference.md`](docs/api-reference.md) | All HTTP endpoints |
| [`docs/agents.md`](docs/agents.md) | How AI agents work |
| [`docs/deployment.md`](docs/deployment.md) | Deployment guide |
| [`docs/kubernetes-architecture.md`](docs/kubernetes-architecture.md) | K8s + KEDA scaling design |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|-------------|-----|
| `429 Too Many Requests` from LLM | Free-tier rate limit hit | Wait, or switch `OPENROUTER_MODEL` to another `:free` model |
| Orchestrator unhealthy | Postgres or Redis not ready | Check `docker compose ps`; wait for health checks to pass |
| Memory service exiting | Missing Python dep | `docker compose up -d --build memory` |
| Workflows stuck in `queued` | Worker crashed or not running | `docker compose up -d worker` |
| Dashboard shows no data | Backend not reachable | Check backend container: `docker logs browsergrid-ai-backend-1` |
