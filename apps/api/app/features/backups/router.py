from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StrictBool
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.db.session import get_db
from app.models import User
from . import service

router = APIRouter(prefix="/backups")
Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_admin)]


class Confirmation(BaseModel):
    confirmed: StrictBool


@router.get("")
def backups(db: Db, admin: Admin):
    return service.list_backups(db)


@router.post("")
def create_backup(db: Db, admin: Admin):
    return service.create(db, admin)


@router.post("/{key}/restore")
def restore_backup(key: UUID, payload: Confirmation, db: Db, admin: Admin):
    if not payload.confirmed:
        raise HTTPException(422, "请确认覆盖当前数据")
    return service.restore(db, key, admin)
