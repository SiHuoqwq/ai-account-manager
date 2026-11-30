from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin, require_user
from app.db.session import get_db
from app.features.accounts.schemas import RenewalCreate, RenewalResponse, SubscriptionCreate, SubscriptionResponse, SubscriptionUpdate
from app.features.subscriptions import service
from app.models import User

router = APIRouter(prefix="/api", tags=["subscriptions"])
Db = Annotated[Session, Depends(get_db)]

@router.get("/subscriptions", response_model=list[SubscriptionResponse])
def subscriptions(db: Db, user: User = Depends(require_user), account_id: int | None = None):
    try:
        return service.list_subscriptions(db, user, account_id)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error

@router.post("/subscriptions", response_model=SubscriptionResponse, status_code=status.HTTP_201_CREATED)
def create_subscription(payload: SubscriptionCreate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.create_subscription(db, payload, user)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error

@router.put("/subscriptions/{subscription_id}", response_model=SubscriptionResponse)
def update_subscription(subscription_id: int, payload: SubscriptionUpdate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.update_subscription(db, subscription_id, payload, user)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.patch("/subscriptions/{subscription_id}", response_model=SubscriptionResponse)
def patch_subscription(subscription_id: int, payload: SubscriptionUpdate, db: Db, user: User = Depends(require_admin)):
    return update_subscription(subscription_id, payload, db, user)

@router.delete("/subscriptions/{subscription_id}", response_model=SubscriptionResponse)
def archive_subscription(subscription_id: int, db: Db, user: User = Depends(require_admin)):
    try:
        return service.archive_subscription(db, subscription_id, user)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error

@router.get("/renewals", response_model=list[RenewalResponse])
def renewals(db: Db, user: User = Depends(require_user), subscription_id: int | None = None):
    try:
        return service.list_renewals(db, user, subscription_id)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error

@router.post("/subscriptions/{subscription_id}/renewals", response_model=RenewalResponse, status_code=status.HTTP_201_CREATED)
def create_renewal(subscription_id: int, payload: RenewalCreate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.create_renewal(db, subscription_id, payload, user)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
