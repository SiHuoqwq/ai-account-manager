from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin, require_user
from app.db.session import get_db
from app.features.accounts import service
from app.features.accounts.schemas import DeviceCreate, DeviceResponse, DeviceUpdate
from app.models import User

router = APIRouter(prefix="/api/devices", tags=["devices"])
Db = Annotated[Session, Depends(get_db)]

@router.get("", response_model=list[DeviceResponse])
def devices(db: Db, user: User = Depends(require_user)):
    return service.list_devices(db, user)

@router.post("", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED)
def create_device(payload: DeviceCreate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.create_device(db, payload, user)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error

@router.put("/{device_id}", response_model=DeviceResponse)
def update_device(device_id: int, payload: DeviceUpdate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.update_device(db, device_id, payload, user)
    except service.ServiceError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error


@router.patch("/{device_id}", response_model=DeviceResponse)
def patch_device(device_id: int, payload: DeviceUpdate, db: Db, user: User = Depends(require_admin)):
    return update_device(device_id, payload, db, user)
