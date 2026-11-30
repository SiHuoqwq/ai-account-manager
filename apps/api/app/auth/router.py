from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status

from app.auth.dependencies import require_admin, require_user
from app.auth.schemas import LoginRequest, UserResponse
from app.auth.service import StaleCredentialsError, authenticate, create_session, revoke_session
from app.models.user import User

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=UserResponse)
def login(payload: LoginRequest, request: Request, response: Response) -> User:
    user = authenticate(str(payload.email), payload.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    try:
        token = create_session(user)
    except StaleCredentialsError as error:
        raise HTTPException(status_code=401, detail="Invalid credentials") from error
    response.set_cookie("session", token, httponly=True, secure=request.url.scheme == "https", samesite="lax", max_age=28800)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response, session: str | None = Cookie(default=None)) -> None:
    if session:
        revoke_session(session)
    response.delete_cookie("session")


@router.get("/me", response_model=UserResponse)
def current_user(user: User = Depends(require_user)) -> User:
    return user


@router.get("/admin-check", response_model=UserResponse)
def admin_check(user: User = Depends(require_admin)) -> User:
    return user
