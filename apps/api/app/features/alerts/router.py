from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin, require_user
from app.db.session import get_db
from app.features.alerts import service
from app.models import User

router = APIRouter(prefix="/api", tags=["alerts"])
Db = Annotated[Session, Depends(get_db)]


@router.get("/dashboard")
def dashboard(db: Db, as_of: date | None = None, user: User = Depends(require_admin)):
    if as_of is None:
        service.generate_alerts(db, user)
    return service.dashboard_data(db, as_of)


@router.post("/alerts/generate")
def generate_alerts(db: Db, as_of: date | None = None, user: User = Depends(require_admin)):
    return {"notifications": service.generate_alerts(db, user, as_of)}


@router.get("/notifications")
def notifications(db: Db, user: User = Depends(require_user)):
    service.generate_alerts(db, user)
    return service.list_notifications(db, user)
