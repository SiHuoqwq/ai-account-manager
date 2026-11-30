from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.auth.service import hash_password
from app.db.base import shanghai_now
from app.db.session import get_db
from app.models import AuditLog, Session as LoginSession, User, UserRole


router = APIRouter()


class EmployeePassword(BaseModel):
    password: SecretStr = Field(min_length=12, max_length=128)


@router.put("/{user_id}/login-password")
def set_login_password(user_id: int, payload: EmployeePassword,
                       db: Annotated[Session, Depends(get_db)],
                       admin: Annotated[User, Depends(require_admin)]):
    changed = db.execute(
        update(User).where(User.id == user_id, User.role == UserRole.EMPLOYEE)
        .values(password_hash=hash_password(payload.password.get_secret_value()))
    )
    if not changed.rowcount:
        raise HTTPException(404, "未找到该员工")
    now = shanghai_now()
    db.execute(update(LoginSession).where(
        LoginSession.user_id == user_id, LoginSession.revoked_at.is_(None)
    ).values(revoked_at=now))
    db.add(AuditLog(actor_user_id=admin.id, occurred_at=now, action="reset_login_password",
                    entity_type="user", entity_id=user_id, summary="设置本系统登录密码"))
    db.commit()
    return {"updated": True}
