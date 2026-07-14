"""FastAPI dependencies: authentication, tenant context, rate limiting."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.middleware.rate_limit import enforce_rate_limit
from src.core.config import settings
from src.core.exceptions import AuthenticationError, AuthorizationError
from src.core.security import hash_api_key
from src.db.session import get_session
from src.models.api_key import ApiKey
from src.models.tenant import Tenant
from src.repositories.api_key_repo import ApiKeyRepository


@dataclass
class AuthContext:
    """Resolved caller identity for the current request."""

    tenant: Tenant
    api_key: ApiKey

    @property
    def tenant_id(self):
        return self.tenant.id


async def get_auth_context(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> AuthContext:
    """Authenticate the request via the API-key header and load its tenant."""

    raw_key = request.headers.get(settings.api_key_header)
    if not raw_key:
        raise AuthenticationError(f"Missing {settings.api_key_header} header.")

    repo = ApiKeyRepository(session)
    api_key = await repo.get_by_hash(hash_api_key(raw_key))
    if api_key is None:
        raise AuthenticationError("Invalid API key.")
    if not api_key.tenant.is_active:
        raise AuthorizationError("Tenant is inactive.")

    # Enforce per-key sliding-window rate limit.
    await enforce_rate_limit(str(api_key.id))

    return AuthContext(tenant=api_key.tenant, api_key=api_key)


async def require_admin(
    auth: AuthContext = Depends(get_auth_context),
) -> AuthContext:
    """Guard admin-only routes.

    Admin access is granted to any authenticated tenant key here; extend with a
    per-key scope column for finer control.
    """

    return auth
