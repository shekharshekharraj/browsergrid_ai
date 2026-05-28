# Kubernetes Architecture (Design Doc)

This repository’s primary runnable deployment path is **Docker Compose**. This document describes the Kubernetes architecture used for interviews and production-style scaling discussions.

## Goals
- Autoscale browser workers based on queue depth
- Keep orchestration state durable and resumable
- Support observability (metrics + dashboards + traces)
- Enable safe rollouts and separation of concerns between services

## Proposed components

### Deployments / StatefulSets
- **backend**: Deployment (stateless)
- **orchestrator**: Deployment (stateless; depends on Postgres + Redis + Weaviate)
- **workers**: Deployment (autoscaled by KEDA)
- **redis**: StatefulSet (or managed Redis)
- **postgres**: StatefulSet (or managed Postgres)
- **weaviate**: StatefulSet (or managed Weaviate)
- **prometheus / grafana**: Deployments (or managed observability)

## Autoscaling with KEDA (concept)
Workers are scaled by KEDA using Redis queue length:
- Scaler watches `task_queue` length
- HPA scales worker replicas from 0..N
- Cooldown and polling intervals tuned to workload

Why this fits:
- Workloads are queue-driven and bursty
- Browser workloads are expensive; scaling to zero saves cost

## Networking
- Internal services via ClusterIP
- Frontend exposed via Ingress (or LoadBalancer)
- Backend/orchestrator exposed via Ingress routes (or API gateway)

## Config & secrets
- ConfigMaps for non-sensitive config
- Secrets for API keys and DB credentials
- Use external secret store when available (Vault / cloud secret manager)

## Observability
- Prometheus scrapes service metrics
- Grafana dashboards for queue depth, worker health, workflow latency
- Optional Langfuse for LLM tracing (egress to Langfuse cloud or self-hosted)

## Failure domains and recovery
- Redis outage pauses scheduling; workers drain
- Postgres protects checkpoints for orchestrator recovery
- MongoDB stores durable results and usage even if UI is restarted

