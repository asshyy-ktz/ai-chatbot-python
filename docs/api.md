# API Reference

Base URL: `http://localhost:8000/api/v1`

All endpoints except `/health*` require an API key in the `X-API-Key` header.
Errors are returned as structured JSON:

```json
{ "error": { "code": "not_found", "message": "Chatbot not found.", "details": {} } }
```

Every response carries an `X-Correlation-ID` header for tracing.

## Authentication

```
X-API-Key: sk_chatbot_<token>
```

Keys are tenant-scoped; all data access is isolated by tenant. Requests are
rate limited per key (default 60 requests / 60 seconds, sliding window).

## Health

| Method | Path            | Description                        |
| ------ | --------------- | ---------------------------------- |
| GET    | `/health`       | Liveness probe                     |
| GET    | `/health/ready` | Readiness (checks Postgres, Redis) |

## Chat

### `POST /chat`
Send a message. Set `"stream": true` to receive an SSE stream instead of JSON.

Request:
```json
{
  "chatbot_id": "uuid",
  "message": "Hello!",
  "conversation_id": "uuid (optional)",
  "external_user_id": "optional",
  "stream": false
}
```

Response (non-streaming):
```json
{
  "conversation_id": "uuid",
  "message": { "id": "uuid", "role": "assistant", "content": "...", "tokens_used": 42, "cost": 0.0004 },
  "provider": "anthropic",
  "model": "claude-sonnet-4-20250514",
  "usage": { "prompt_tokens": 30, "completion_tokens": 12, "total_tokens": 42, "cost": 0.0004 }
}
```

### `POST /chat/stream`
Dedicated SSE endpoint. Emits `data: {StreamChunk}` events and a final
`data: [DONE]`. Chunk types: `token`, `done`, `error`.

```
data: {"type": "token", "delta": "Hel", "conversation_id": "uuid"}
data: {"type": "token", "delta": "lo"}
data: {"type": "done", "usage": {"total_tokens": 42, "cost": 0.0004}}
data: [DONE]
```

### `POST /chat/attachments` (multipart/form-data)
Send a message with PDF/image attachments. Fields: `chatbot_id`, `message`,
optional `conversation_id`, and one or more `files`. PDF text is extracted and
appended to context; images are passed to vision-capable models.

## Conversations

| Method | Path                    | Description                       |
| ------ | ----------------------- | --------------------------------- |
| GET    | `/conversations`        | List conversations (paginated)    |
| GET    | `/conversations/{id}`   | Get a conversation with messages  |
| DELETE | `/conversations/{id}`   | Delete a conversation             |

## Chatbots

| Method | Path              | Description                |
| ------ | ----------------- | -------------------------- |
| POST   | `/chatbots`       | Create a chatbot config    |
| GET    | `/chatbots`       | List chatbots              |
| GET    | `/chatbots/{id}`  | Get a chatbot              |
| PUT    | `/chatbots/{id}`  | Update a chatbot           |
| DELETE | `/chatbots/{id}`  | Delete a chatbot           |

Chatbot config: `name`, `system_prompt`, `provider` (`openai|anthropic|gemini`),
`model`, `temperature` (0–2), `max_tokens`.

## Admin

| Method | Path                                            | Description                     |
| ------ | ----------------------------------------------- | ------------------------------- |
| GET    | `/admin/usage?start_date&end_date&provider`     | Usage report + per-model rows   |
| GET    | `/admin/costs?start_date&end_date`              | Cost totals grouped by provider |

## Webhooks

| Method | Path              | Description                      |
| ------ | ----------------- | -------------------------------- |
| POST   | `/webhooks`       | Subscribe to an event            |
| GET    | `/webhooks`       | List subscriptions               |
| DELETE | `/webhooks/{id}`  | Delete a subscription            |

Events: `message.created`, `message.completed`, `conversation.created`,
`moderation.blocked`. Deliveries are HMAC-signed via the `X-Webhook-Signature`
header (`sha256=<hex>`) using the subscription secret.

## WebSocket

`GET /ws/chat?api_key=<key>` — real-time chat. Send `ChatRequest` JSON frames;
receive `StreamChunk` frames (`token` / `done` / `error`). The server sends
`{"type": "ping"}` heartbeats every 30s.
