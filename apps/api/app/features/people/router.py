from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin, require_user
from app.db.session import get_db
from app.features.people.passwords import router as passwords_router
from app.features.people.overview import person_overview
from app.features.accounts import service
from app.features.accounts.schemas import PersonCreate, PersonResponse, PersonUpdate
from app.features.workflows.schemas import Start
from app.features.workflows.service import start_run
from app.models import User

router = APIRouter(prefix="/api/people", tags=["people"])
router.include_router(passwords_router)
Db = Annotated[Session, Depends(get_db)]


@router.get("/{person_key}/overview")
def overview(person_key: str, db: Db, user: User = Depends(require_user)):
    if person_key == "me":
        person_id = user.id
    elif person_key.isascii() and person_key.isdecimal() and len(person_key) <= 18:
        person_id = int(person_key)
    else:
        raise HTTPException(404, "人员不存在")
    if user.role != "admin" and person_id != user.id:
        raise HTTPException(403, "只能查看自己的详情")
    person = db.get(User, person_id)
    if person is None:
        raise HTTPException(404, "人员不存在")
    return person_overview(db, person, user.role == "admin")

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
    if user_id == user.id and (payload.is_active is False or payload.role == "employee"):
        raise HTTPException(422, "不能停用自己的管理员账号或移除自身管理权限")
    if payload.is_active is False:
        start_run(db, user, user_id, "offboarding", Start())
    try:
        return service.update_person(db, user_id, payload, user)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.patch("/{user_id}", response_model=PersonResponse)
def patch_person(user_id: int, payload: PersonUpdate, db: Db, user: User = Depends(require_admin)):
    return update_person(user_id, payload, db, user)
