# API Reference

This doc summarizes HTTP endpoints exposed by BrowserGrid services.

## Conventions
Where enabled, JSON responses use the envelope:

```json
{
  "success": true,
  "data": { },
  "error": null,
  "timestamp": "2026-05-28T12:34:56.789Z"
}
```

## Backend (FastAPI)

### Health
- `GET /health`

### LLM Usage
- `GET /llm/usage/today`

### Workflows
- `GET /workflows/all`
- `POST /workflows/submit`
- `GET /workflow/{job_id}`

### Workers
- `GET /workers`

### Logs
- `GET /logs/recent`
- `WebSocket /ws/logs`

## Orchestrator (FastAPI + LangGraph)

### Health
- `GET /health`

### Run workflow graph
- `POST /run` (job search graph)

## Memory service (FastAPI)

### Health
- `GET /health`

### Workflow memory
- `POST /memory/workflow`
- `GET /memory/workflow/similar?url=...&limit=3`

### Page knowledge
- `POST /memory/page`
- `GET /memory/page?url=...`

### Execution context
- `GET /memory/context?url=...`

