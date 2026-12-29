"""Keys for other apps: a bearer key that reads its owner's training days and with the scope
"invite" makes a one-time link for a new account; nothing else.

Deny by default: a key only reaches the routes in TOKEN_ROUTES, with the scope given there.
Account, the Garmin key, other keys and administration are never reachable with a key, and every
route added later stays closed until it is listed here (tests/test_tokens.py checks every route).
A key belongs to its person: it answers for them alone, and ends with their account.
"""

import hashlib
import secrets
from datetime import timedelta

from fastapi import Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.api_token import SCOPE_CALENDAR, SCOPE_INVITE, SCOPE_READ, SCOPES, ApiToken
from app.models.user import User
from app.services import security_log
from app.services.auth_service import utcnow
from app.services.client_address import client_ip
from app.services.login_rate_limiter import LoginRateLimiter

# Without the product's name: a key outlives a rename
TOKEN_PREFIX = "ak_"
TOKENS_PER_ACCOUNT = 20
# last_used_at is written at most this often, like a session's last_seen_at
LAST_USED_INTERVAL = timedelta(minutes=5)

# Any valid key, whatever it may do
ANY_SCOPE = "any"
# Plain paths below the /api mount, without parameters
TOKEN_ROUTES: dict[tuple[str, str], str] = {
    ("GET", "/v1/overview/today"): SCOPE_READ,
    ("GET", "/v1/overview/days"): SCOPE_READ,
    ("GET", "/v1/overview/workouts"): SCOPE_READ,
    ("GET", "/v1/plan/calendar.ics"): SCOPE_CALENDAR,
    # Only as long as the key's owner may invite here themselves (connect_service.invite)
    ("POST", "/v1/connect/invitations"): SCOPE_INVITE,
    # A key can end itself: the overview does it when the person disconnects there
    ("DELETE", "/v1/connect/token"): ANY_SCOPE,
}
# A calendar app subscribes to an address and cannot send a header: here, and only here, the key
# may come as ?key=. Such an address ends up in the calendar app and in the logs of proxies, which
# is why its key opens nothing else.
QUERY_KEY_ROUTES: frozenset[tuple[str, str]] = frozenset({("GET", "/v1/plan/calendar.ics")})

# Wrong keys per address; a key has 256 random bits, so this mainly keeps the log quiet
token_rate_limiter = LoginRateLimiter(name="token", account_limit=20, ip_limit=20)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def bearer_token(request: Request) -> str | None:
    value = request.headers.get("Authorization", "")
    scheme, _, token = value.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _route(request: Request) -> tuple[str, str]:
    path = request.scope["path"]
    root = request.scope.get("root_path", "")
    if root and path.startswith(root):
        path = path[len(root) :]
    return request.method, path


def query_token(request: Request) -> str | None:
    """The key in the address, on the routes that allow it."""
    if _route(request) not in QUERY_KEY_ROUTES:
        return None
    return request.query_params.get("key", "").strip() or None


def _invalid() -> AppError:
    return AppError(
        status.HTTP_401_UNAUTHORIZED,
        "token_invalid",
        "The key is invalid, expired or revoked",
        headers={"WWW-Authenticate": "Bearer"},
    )


def token_read(token: ApiToken) -> dict:
    return {
        "id": token.id,
        "label": token.label,
        # What an older version does not know (after going back to it) is left out
        "scopes": [scope for scope in SCOPES if scope in token.scope_set],
        "created_at": token.created_at,
        "last_used_at": token.last_used_at,
        "expires_at": token.expires_at,
        "revoked_at": token.revoked_at,
    }


def _authorize(request: Request, token: ApiToken) -> None:
    scope = TOKEN_ROUTES.get(_route(request))
    if scope is None:
        raise AppError(status.HTTP_403_FORBIDDEN, "token_not_allowed", "A key cannot use this endpoint")
    if scope != ANY_SCOPE and scope not in token.scope_set:
        raise AppError(status.HTTP_403_FORBIDDEN, "token_missing_scope", f"This key lacks '{scope}'", scope=scope)


def authenticate(db: Session, request: Request, raw: str) -> User:
    """The owner of a valid key that may use this route; refuses everything else."""
    address = client_ip(request) or "unknown"
    token = db.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(raw)))
    now = utcnow()
    if (
        token is None
        or token.revoked_at is not None
        or (token.expires_at is not None and token.expires_at <= now)
        or not token.user.is_active
    ):
        # Only what is wrong meets the limit. vorzimma asks for a whole household from one address:
        # a key somebody withdrew must not keep the others out, and still hears that it is refused
        try:
            token_rate_limiter.check(address, address)
        except AppError:
            if token is None:
                raise
        else:
            security_log.record(db, "auth.token_failed", request=request, commit=False)
            security_log.count_failure(db, token_rate_limiter, address, request, ip_key=address)
            db.commit()
        raise _invalid()
    _authorize(request, token)
    if token.last_used_at is None or now - token.last_used_at >= LAST_USED_INTERVAL:
        token.last_used_at = now
        db.commit()
    request.state.api_token = token
    return token.user


# ---------- Management (with a session only) ----------


def list_tokens(db: Session, user: User) -> list[dict]:
    query = select(ApiToken).where(ApiToken.user_id == user.id).order_by(ApiToken.created_at.desc(), ApiToken.id.desc())
    return [token_read(token) for token in db.scalars(query)]


def check_new(db: Session, user: User) -> None:
    """Refuses a key beyond the limit."""
    active = db.scalar(
        select(func.count()).select_from(ApiToken).where(ApiToken.user_id == user.id, ApiToken.revoked_at.is_(None))
    )
    if active >= TOKENS_PER_ACCOUNT:
        raise AppError(
            status.HTTP_409_CONFLICT,
            "token_limit_reached",
            f"At most {TOKENS_PER_ACCOUNT} keys per account",
            max=TOKENS_PER_ACCOUNT,
        )


def create(db: Session, user: User, label: str, scopes: list[str], expires_in_days: int | None) -> dict:
    check_new(db, user)
    raw = TOKEN_PREFIX + secrets.token_urlsafe(32)
    now = utcnow()
    token = ApiToken(
        user_id=user.id,
        label=label.strip(),
        token_hash=hash_token(raw),
        scopes=",".join(sorted(set(scopes), key=SCOPES.index)),
        created_at=now,
        expires_at=now + timedelta(days=expires_in_days) if expires_in_days else None,
    )
    db.add(token)
    db.flush()
    security_log.record(
        db, "token.created", actor=user, target=user, commit=False, label=token.label, scopes=token.scopes
    )
    db.commit()
    db.refresh(token)
    return {**token_read(token), "token": raw}


def revoke(db: Session, user: User, token_id: int) -> None:
    """Revoking twice is fine; somebody else's key is as unknown as one that does not exist."""
    token = db.scalar(select(ApiToken).where(ApiToken.id == token_id, ApiToken.user_id == user.id))
    if token is None:
        raise AppError(status.HTTP_404_NOT_FOUND, "token_not_found", "Key not found")
    if token.revoked_at is not None:
        return
    token.revoked_at = utcnow()
    security_log.record(db, "token.revoked", actor=user, target=user, commit=False, label=token.label)
    db.commit()
