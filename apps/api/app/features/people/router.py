from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin, require_user
from app.db.session import get_db
from app.features.accounts import service
from app.features.accounts.schemas import PersonCreate, PersonResponse, PersonUpdate
from app.models import User

router = APIRouter(prefix="/api/people", tags=["people"])
Db = Annotated[Session, Depends(get_db)]

@router.get("", response_model=list[PersonResponse])
def people(db: Db, user: User = Depends(require_user)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")
    return service.list_people(db)

@router.post("", response_model=PersonResponse, status_code=status.HTTP_201_CREATED)
def create_person(payload: PersonCreate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.create_person(db, payload, user)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error

@router.put("/{user_id}", response_model=PersonResponse)
def update_person(user_id: int, payload: PersonUpdate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.update_person(db, user_id, payload, user)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.patch("/{user_id}", response_model=PersonResponse)
def patch_person(user_id: int, payload: PersonUpdate, db: Db, user: User = Depends(require_admin)):
    return update_person(user_id, payload, db, user)
