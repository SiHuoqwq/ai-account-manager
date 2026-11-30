from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.db.session import get_db
from app.features.billing.calculation import build_cost_report
from app.models import User

router = APIRouter(prefix="/api/billing", tags=["billing"])
Db = Annotated[Session, Depends(get_db)]


@router.get("/cost-report")
def cost_report(db: Db, as_of: date | None = None, user: User = Depends(require_admin)):
    return build_cost_report(db, as_of)
