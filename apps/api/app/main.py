from fastapi import FastAPI

from app.auth.router import router as auth_router
from app.core.config import get_settings
from app.features.accounts.router import router as accounts_router
from app.features.alerts.router import router as alerts_router
from app.features.billing.router import router as billing_router
from app.features.devices.router import router as devices_router
from app.features.import_export.router import router as import_export_router
from app.features.people.router import router as people_router
from app.features.subscriptions.router import router as subscriptions_router
from app.features.workflows.router import router as workflows_router

settings = get_settings()
app = FastAPI(title=settings.app_name)
app.include_router(auth_router)
app.include_router(accounts_router)
app.include_router(people_router)
app.include_router(devices_router)
app.include_router(subscriptions_router)
app.include_router(billing_router)
app.include_router(alerts_router)
app.include_router(workflows_router)
app.include_router(import_export_router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
