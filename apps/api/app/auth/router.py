from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth.dependencies import require_admin, require_user
from app.auth.schemas import LoginRequest, UserResponse
from app.auth.service import authenticate, create_session
from app.models.user import User

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=UserResponse)
def login(payload: LoginRequest, response: Response) -> User:
    user = authenticate(str(payload.email), payload.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    response.set_cookie("session", create_session(user), httponly=True, secure=False, samesite="lax", max_age=28800)
    return user


@router.get("/me", response_model=UserResponse)
def current_user(user: User = Depends(require_user)) -> User:
    return user


@router.get("/admin-check", response_model=UserResponse)
def admin_check(user: User = Depends(require_admin)) -> User:
    return user
