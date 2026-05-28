# Deployment

## Docker Compose (recommended for this repo)

### Prerequisites
- Docker Desktop
- A MongoDB Atlas connection string (`MONGO_URL`)
- An OpenRouter key (`OPENROUTER_API_KEY`)

### Configure
Copy `.env.example` → `.env` and fill in:
- `MONGO_URL`
- `OPENROUTER_API_KEY`

### Start

```bash
docker compose up -d --build
```

### Verify
- Dashboard: `http://localhost:3000`
- Orchestrator health: `http://localhost:8001/health`
- Memory health: `http://localhost:8082/health`
- Grafana: `http://localhost:3001`

## Kubernetes (concept)
See `docs/kubernetes-architecture.md`.

