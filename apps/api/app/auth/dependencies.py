from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status

from app.auth.service import get_session_user
from app.models.user import User


def require_user(session: Annotated[str | None, Cookie()] = None) -> User:
    user = get_session_user(session)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return user


def require_admin(user: Annotated[User, Depends(require_user)]) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required")
    return user
