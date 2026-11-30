from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin, require_user
from app.db.session import get_db
from app.features.alerts import service
from app.db.base import shanghai_now
from app.models import AuditLog, Subscription, User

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


@router.post("/alerts/duplicates/{first_id}/{second_id}")
def review_duplicate(first_id: int, second_id: int, decision: Literal["duplicate", "retain"],
                     db: Db, user: User = Depends(require_admin)):
    now = shanghai_now()
    pair = sorted((first_id, second_id))
    if not any(candidate["subscription_ids"] == pair for candidate in service.duplicate_candidates(db, now.date())):
        raise HTTPException(409, "该订阅组合已处理或已不符合候选条件")
    db.add(AuditLog(actor_user_id=user.id, occurred_at=now, action="review_duplicate",
                    entity_type="subscription", entity_id=pair[0],
                    after_data={"other_subscription_id": pair[1], "decision": decision}))
    db.commit()
    return {"subscription_ids": pair, "decision": decision}


@router.post("/alerts/subscriptions/{subscription_id}/confirm-use")
def confirm_use(subscription_id: int, db: Db, user: User = Depends(require_admin)):
    subscription = db.get(Subscription, subscription_id)
    now = shanghai_now()
    if subscription is None:
        raise HTTPException(404, "订阅不存在")
    if subscription.status != "active" or subscription.archived_at or subscription.start_date > now.date() or not service._active_user_ids(subscription.account, now.date()):
        raise HTTPException(409, "请核对订阅状态与有效使用人")
    db.add(AuditLog(actor_user_id=user.id, occurred_at=now, action="confirm_use",
                    entity_type="subscription", entity_id=subscription_id))
    db.commit()
    return {"confirmed_at": now}


@router.get("/notifications")
def notifications(db: Db, user: User = Depends(require_user)):
    if user.role == "admin":
        service.generate_alerts(db, user)
    return service.list_notifications(db, user)
