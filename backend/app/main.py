from fastapi import Depends, FastAPI
from fastapi.openapi.utils import get_openapi

from app import __version__
from app.api.contract import INTERNAL_NOTE, STABILITY_KEY, is_stable
from app.api.dependencies.auth import require_admin, require_user
from app.api.routers.account import router as account_router
from app.api.routers.activities import router as activities_router
from app.api.routers.admin import router as admin_router
from app.api.routers.auth import router as auth_router
from app.api.routers.balance import router as balance_router
from app.api.routers.challenges import router as challenges_router
from app.api.routers.connect import router as connect_router
from app.api.routers.entries import router as entries_router
from app.api.routers.garmin import router as garmin_router
from app.api.routers.health import router as health_router
from app.api.routers.invitations import router as invitations_router
from app.api.routers.meta import router as meta_router
from app.api.routers.oidc import router as oidc_router
from app.api.routers.overview import router as overview_router
from app.api.routers.plan import router as plan_router
from app.api.routers.push import router as push_router
from app.api.routers.recovery import router as recovery_router
from app.api.routers.setup import router as setup_router
from app.config import APP_NAME, api_docs_enabled
from app.middleware.body_limit import limit_body
from app.middleware.csrf import enforce_csrf
from app.services.auth_service import SESSION_COOKIE_NAME
from app.services.token_service import ANY_SCOPE, TOKEN_ROUTES

# API docs only on request (API_DOCS=true); not public in production
_docs = api_docs_enabled()
app = FastAPI(
    title=f"{APP_NAME} API",
    version=__version__,
    docs_url="/docs" if _docs else None,
    redoc_url="/redoc" if _docs else None,
    openapi_url="/openapi.json" if _docs else None,
)
app.middleware("http")(enforce_csrf)
# Registered last, so it runs first: a large body is refused before anything reads it
app.middleware("http")(limit_body)

# Mounted under /api by app.web: /api/v1/activities → /v1/activities here
app.include_router(health_router)
app.include_router(meta_router, prefix="/v1", tags=["meta"])
app.include_router(setup_router, prefix="/v1/setup", tags=["setup"])
app.include_router(auth_router, prefix="/v1/auth", tags=["auth"])
app.include_router(oidc_router, prefix="/v1/auth/oidc", tags=["auth"])
app.include_router(invitations_router, prefix="/v1/invites", tags=["invitations"])
# Not under `protected`: the overview's server collects its key without a session
app.include_router(connect_router, prefix="/v1/connect", tags=["connect"])
protected = [Depends(require_user)]
app.include_router(account_router, prefix="/v1/account", tags=["account"], dependencies=protected)
app.include_router(garmin_router, prefix="/v1/garmin", tags=["garmin"], dependencies=protected)
app.include_router(admin_router, prefix="/v1/admin", tags=["admin"], dependencies=[Depends(require_admin)])
app.include_router(activities_router, prefix="/v1", tags=["activities"], dependencies=protected)
app.include_router(plan_router, prefix="/v1/plan", tags=["plan"], dependencies=protected)
app.include_router(recovery_router, prefix="/v1/recovery", tags=["recovery"], dependencies=protected)
app.include_router(balance_router, prefix="/v1/balance", tags=["balance"], dependencies=protected)
app.include_router(entries_router, prefix="/v1/health-entries", tags=["health"], dependencies=protected)
app.include_router(challenges_router, prefix="/v1/challenges", tags=["challenges"], dependencies=protected)
app.include_router(push_router, prefix="/v1/push", tags=["push"], dependencies=protected)
app.include_router(overview_router, prefix="/v1/overview", tags=["overview"], dependencies=protected)


def build_openapi() -> dict:
    """The OpenAPI document, with every operation marked stable or internal (app/api/contract.py)
    and the operations a key for other apps reaches marked with its scope."""
    if app.openapi_schema is not None:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes)
    schema["servers"] = [{"url": "/api"}]
    schema.setdefault("components", {})["securitySchemes"] = {
        "session": {"type": "apiKey", "in": "cookie", "name": SESSION_COOKIE_NAME},
        "apiKey": {"type": "http", "scheme": "bearer", "description": "Key for other apps (ak_…)"},
    }
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            stable = is_stable(method, path)
            operation[STABILITY_KEY] = "stable" if stable else "internal"
            if not stable:
                operation["description"] = f"{operation.get('description', '').strip()}\n\n{INTERNAL_NOTE}".strip()
            scope = TOKEN_ROUTES.get((method.upper(), path))
            if scope is None:
                continue
            if scope == ANY_SCOPE:
                operation["security"] = [{"apiKey": []}]
                note = "Key for other apps: any."
            else:
                operation["security"] = [{"session": []}, {"apiKey": [scope]}]
                note = f"Key for other apps: scope `{scope}`."
            operation["description"] = f"{operation.get('description', '').strip()}\n\n{note}".strip()
    app.openapi_schema = schema
    return schema


app.openapi = build_openapi
