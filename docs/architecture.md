# Architecture

`ai-chatbot-python` follows a clean, layered architecture. Dependencies point
inward: the API layer depends on services, services depend on repositories and
provider interfaces, and the domain layer (models, schemas, exceptions) has no
outward dependencies.

```
┌─────────────────────────────────────────────────────────────┐
│                        API Layer (FastAPI)                    │
│  routes/ (chat, chatbots, conversations, admin, webhooks, ws) │
│  middleware/ (correlation, rate_limit)  dependencies.py       │
└───────────────┬───────────────────────────────┬──────────────┘
                │                               │
        ┌───────▼────────┐             ┌────────▼─────────┐
        │  Service Layer │             │  Domain Layer    │
        │  chat_service  │────────────▶│  models/ schemas/│
        │  memory_service│             │  exceptions      │
        │  moderation    │             └──────────────────┘
        │  webhook       │
        │  llm/ (providers, factory)   │
        └───────┬────────┘
                │
        ┌───────▼────────────────────────────┐
        │  Repository Layer (SQLAlchemy async)│
        │  chatbot / conversation / message   │
        │  usage / api_key repositories       │
        └───────┬───────────────────┬─────────┘
                │                   │
          ┌─────▼─────┐       ┌─────▼─────┐
          │ PostgreSQL│       │   Redis   │
          └───────────┘       └───────────┘
```

## Request lifecycle (chat)

```mermaid
sequenceDiagram
    participant C as Client
    participant API as FastAPI route
    participant Auth as Auth dependency
    participant CS as ChatService
    participant Mod as Moderation
    participant Mem as MemoryService (Redis)
    participant P as Provider (+fallback)
    participant DB as PostgreSQL

    C->>API: POST /api/v1/chat (X-API-Key)
    API->>Auth: resolve tenant + rate limit
    Auth-->>API: AuthContext
    API->>CS: send_message(tenant, request)
    CS->>Mod: check(message)
    Mod-->>CS: verdict
    CS->>Mem: load history + build context
    CS->>P: complete(context) with fallback
    P-->>CS: CompletionResult (+usage)
    CS->>DB: persist messages + usage_log
    CS->>Mem: update session cache
    CS-->>API: ChatResponse
    API-->>C: 200 JSON (or SSE stream)
```

## Key design decisions

- **Provider abstraction** — every LLM lives behind `LLMProvider`
  (`complete` / `stream`). The service layer never imports a concrete SDK, so
  adding a provider is one class + one factory branch.
- **Fallback chain** — `ProviderFactory.fallback_chain()` returns the primary
  provider followed by configured fallbacks (credentialed only). A
  `ProviderError` on one provider transparently advances to the next.
- **Context-window management** — `MemoryService.build_context()` keeps the
  system prompt and newest turns, dropping the oldest messages once the token
  budget (minus reserved output) is exceeded.
- **Multi-tenancy** — every row carries `tenant_id`; repositories filter by it,
  and API keys resolve to exactly one tenant. Rate limiting is per API key via
  a Redis sliding window (atomic Lua script).
- **Observability** — structured JSON logs carry a per-request correlation id
  set by middleware and returned in `X-Correlation-ID`.
