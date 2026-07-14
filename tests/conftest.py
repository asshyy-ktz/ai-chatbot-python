"""Shared pytest fixtures: in-memory DB, fake Redis, mocked providers, client."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from fakeredis import aioredis as fake_aioredis
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import src.utils.redis_client as redis_client
from src.core.security import generate_api_key, hash_api_key
from src.db.base import Base
from src.db.session import get_session
from src.main import app
from src.models import ApiKey, Chatbot, Tenant
from src.services.llm.base import ChatMessage, CompletionResult, StreamEvent


# --------------------------------------------------------------------- redis
@pytest.fixture(autouse=True)
def fake_redis(monkeypatch: pytest.MonkeyPatch):
    """Replace the shared Redis client with fakeredis for the whole test."""

    client = fake_aioredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(redis_client, "_client", client)
    # Skip Lua-based rate limiting (fakeredis has no Lua): make it a no-op.
    monkeypatch.setattr(
        "src.api.dependencies.enforce_rate_limit",
        _noop_rate_limit,
    )
    return client


async def _noop_rate_limit(identity: str) -> None:
    return None


# ------------------------------------------------------------------ database
@pytest.fixture
async def engine():
    eng = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def session_factory(engine):
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture
async def db_session(session_factory) -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session
        await session.commit()


@pytest.fixture
async def seeded(session_factory):
    """Create a tenant + chatbot + api key. Returns the raw key and ids."""

    raw_key = generate_api_key()
    async with session_factory() as session:
        tenant = Tenant(name="Acme", slug=f"acme-{uuid.uuid4().hex[:8]}", is_active=True)
        session.add(tenant)
        await session.flush()

        api_key = ApiKey(
            tenant_id=tenant.id,
            name="default",
            key_hash=hash_api_key(raw_key),
            key_prefix=raw_key[:12],
            is_active=True,
        )
        chatbot = Chatbot(
            tenant_id=tenant.id,
            name="Support Bot",
            system_prompt="You are helpful.",
            provider="anthropic",
            model="claude-sonnet-4-20250514",
            temperature=0.5,
            max_tokens=1024,
        )
        session.add_all([api_key, chatbot])
        await session.commit()
        return {
            "raw_key": raw_key,
            "tenant_id": tenant.id,
            "chatbot_id": chatbot.id,
        }


# -------------------------------------------------------------------- client
@pytest.fixture
async def client(session_factory) -> AsyncIterator[AsyncClient]:
    async def _override_get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_session] = _override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ------------------------------------------------------------- fake provider
class FakeProvider:
    """Deterministic provider used to exercise the service layer without network."""

    name = "anthropic"
    is_configured = True

    def __init__(self, reply: str = "Hello from the bot.") -> None:
        self.reply = reply

    async def complete(self, *, messages, model, temperature, max_tokens) -> CompletionResult:
        return CompletionResult(
            content=self.reply,
            model=model,
            prompt_tokens=11,
            completion_tokens=7,
        )

    async def stream(self, *, messages, model, temperature, max_tokens):
        for token in self.reply.split(" "):
            yield StreamEvent(delta=token + " ")
        yield StreamEvent(done=True, prompt_tokens=11, completion_tokens=7)


@pytest.fixture
def patch_providers(monkeypatch: pytest.MonkeyPatch):
    provider = FakeProvider()
    monkeypatch.setattr(
        "src.services.chat_service.provider_factory.fallback_chain",
        lambda primary: [provider],
    )

    async def _no_moderation(text: str):
        from src.services.moderation_service import ModerationResult

        return ModerationResult(flagged=False, categories=[])

    monkeypatch.setattr(
        "src.services.moderation_service.ModerationService.check", staticmethod(_no_moderation)
    )
    return provider


# Expose ChatMessage for tests that build contexts directly.
__all__ = ["ChatMessage"]
