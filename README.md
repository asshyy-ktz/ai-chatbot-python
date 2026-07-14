# ai-chatbot-python

[![CI](https://github.com/your-org/ai-chatbot-python/actions/workflows/ci.yml/badge.svg)](./.github/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-async-009688.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](./LICENSE)
[![Ruff](https://img.shields.io/badge/lint-ruff-000000.svg)](https://docs.astral.sh/ruff/)

A production-ready, multi-provider AI chatbot API. Ships streaming responses,
conversation memory, per-tenant isolation, token/cost tracking, content
moderation, file attachments, webhooks, and a WebSocket channel — behind a
clean, layered, fully-async architecture.

## Features

- **Multi-provider LLMs** — OpenAI (GPT-4o), Anthropic (Claude Sonnet 4),
  Google (Gemini 2.5 Flash) behind one interface, switchable per chatbot.
- **Graceful fallback** — a `ProviderError` transparently advances to the next
  configured provider.
- **Streaming** — Server-Sent Events and WebSocket, with a non-streaming fallback.
- **Conversation memory** — persisted in PostgreSQL, cached in Redis (1h TTL),
  with automatic context-window truncation.
- **Token & cost tracking** — per-message usage and cost, aggregated for admin
  reporting.
- **Multi-tenant** — API-key isolation and per-key Redis sliding-window rate limiting.
- **Content moderation** — local blocklist + OpenAI moderation, fails safe.
- **File attachments** — PDF text extraction (pdfplumber) and image vision context.
- **Webhooks** — HMAC-signed event callbacks.
- **Observability** — structured JSON logs with per-request correlation ids.
- **Health/readiness probes**, custom exception hierarchy, typed Pydantic v2 schemas.

## Architecture

```mermaid
flowchart TD
    Client -->|HTTP / SSE / WS| API[FastAPI API Layer]
    API --> Svc[Service Layer]
    Svc --> LLM[LLM Providers + Fallback]
    Svc --> Repo[Repository Layer]
    Repo --> PG[(PostgreSQL)]
    Svc --> Redis[(Redis: cache + rate limit)]
    LLM --> OpenAI & Anthropic & Gemini
```

See [docs/architecture.md](docs/architecture.md) for the full component and
request-lifecycle diagrams.

## Quick start (Docker)

```bash
cp .env.example .env          # add your provider API keys
make docker-up                # api + postgres + redis + pgadmin
# API:      http://localhost:8000/api/v1
# Docs:     http://localhost:8000/docs
# pgAdmin:  http://localhost:5050  (admin@example.com / admin)
```

Migrations run automatically on container start.

## Local development

```bash
make install                  # pip install -e ".[dev]"
# start postgres + redis (e.g. via docker compose), then:
make migrate                  # alembic upgrade head
make dev                      # uvicorn with autoreload
make test                     # pytest with coverage
make lint                     # ruff
```

## API reference

Full details in [docs/api.md](docs/api.md).

| Method | Endpoint                        | Description                    |
| ------ | ------------------------------- | ------------------------------ |
| POST   | `/api/v1/chat`                  | Send a message (JSON or SSE)   |
| POST   | `/api/v1/chat/stream`           | SSE streaming                  |
| POST   | `/api/v1/chat/attachments`      | Message with PDF/image files   |
| GET    | `/api/v1/conversations`         | List conversations             |
| GET    | `/api/v1/conversations/{id}`    | Get conversation + messages    |
| DELETE | `/api/v1/conversations/{id}`    | Delete conversation            |
| POST   | `/api/v1/chatbots`              | Create chatbot config          |
| GET    | `/api/v1/chatbots`              | List chatbots                  |
| PUT    | `/api/v1/chatbots/{id}`         | Update chatbot                 |
| GET    | `/api/v1/admin/usage`           | Usage analytics                |
| GET    | `/api/v1/admin/costs`           | Cost breakdown                 |
| POST   | `/api/v1/webhooks`              | Manage webhook subscriptions   |
| WS     | `/api/v1/ws/chat`               | Real-time chat                 |
| GET    | `/api/v1/health`                | Health check                   |

### Example

```bash
# Create a chatbot
curl -X POST http://localhost:8000/api/v1/chatbots \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"name":"Support","model":"claude-sonnet-4-20250514","provider":"anthropic"}'

# Chat
curl -X POST http://localhost:8000/api/v1/chat \
  -H "X-API-Key: $API_KEY" -H "Content-Type: application/json" \
  -d '{"chatbot_id":"<id>","message":"Hello!"}'
```

## Environment variables

See [.env.example](.env.example) for the full list. Key ones:

| Variable                  | Description                                   |
| ------------------------- | --------------------------------------------- |
| `DATABASE_URL`            | Async Postgres DSN (`postgresql+asyncpg://…`) |
| `REDIS_URL`               | Redis DSN                                      |
| `SECRET_KEY`              | Used to HMAC-hash API keys                     |
| `OPENAI_API_KEY`          | OpenAI credentials                             |
| `ANTHROPIC_API_KEY`       | Anthropic credentials                          |
| `GOOGLE_API_KEY`          | Google Gemini credentials                      |
| `PROVIDER_FALLBACK_ORDER` | Comma-separated fallback order                 |
| `RATE_LIMIT_REQUESTS`     | Requests allowed per window, per key           |
| `MAX_CONTEXT_TOKENS`      | Context-window budget for truncation           |

## Project layout

```
src/
  api/         routes, middleware, dependencies
  core/        config, security, exceptions, logging
  db/          async engine, declarative base
  models/      SQLAlchemy ORM models
  schemas/     Pydantic v2 DTOs
  services/    chat orchestration, memory, moderation, webhooks, llm/
  repositories/ async data access
  utils/       token counting, cost, file parsing, redis
tests/         unit, integration, e2e
alembic/       migrations
docker/        Dockerfile, docker-compose.yml
```

## Screenshots

_Swagger UI at `/docs` — placeholder._

## License

[MIT](LICENSE)
