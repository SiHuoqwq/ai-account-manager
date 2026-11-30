from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin, require_user
from app.db.session import get_db
from app.features.accounts import service
from app.features.accounts.schemas import AccountCreate, AccountResponse, AccountUpdate, AssignmentCreate, AssignmentEnd, AssignmentResponse, DeviceAssignmentCreate, DeviceAssignmentResponse, ToolCreate, ToolResponse, ToolUpdate
from app.models import AccountStatus, User

router = APIRouter(prefix="/api", tags=["accounts"])
Db = Annotated[Session, Depends(get_db)]


def fail(error: service.ServiceError) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail=str(error))


def account_response(account, viewer: User | None = None) -> AccountResponse:
    return AccountResponse.model_validate(service.serialize_account(account, viewer=viewer))


@router.get("/tools", response_model=list[ToolResponse])
def tools(db: Db, user: User = Depends(require_user)):
    return service.list_tools(db)


@router.post("/tools", response_model=ToolResponse, status_code=status.HTTP_201_CREATED)
def create_tool(payload: ToolCreate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.create_tool(db, payload, user)
    except service.ServiceError as error:
        raise fail(error) from error


@router.put("/tools/{tool_id}", response_model=ToolResponse)
def update_tool(tool_id: int, payload: ToolUpdate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.update_tool(db, tool_id, payload, user)
    except service.ServiceError as error:
        raise fail(error) from error


@router.patch("/tools/{tool_id}", response_model=ToolResponse)
def patch_tool(tool_id: int, payload: ToolUpdate, db: Db, user: User = Depends(require_admin)):
    return update_tool(tool_id, payload, db, user)


@router.get("/accounts", response_model=list[AccountResponse])
def accounts(db: Db, user: User = Depends(require_user), tool_id: int | None = None, status_filter: AccountStatus | None = Query(default=None, alias="status"), owner_user_id: int | None = None, search: str | None = None):
    return [account_response(account, user) for account in service.list_accounts(db, user, tool_id, status_filter, owner_user_id, search)]


@router.post("/accounts", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
def create_account(payload: AccountCreate, db: Db, user: User = Depends(require_admin)):
    try:
        return account_response(service.create_account(db, payload, user))
    except service.ServiceError as error:
        raise fail(error) from error


@router.get("/accounts/{account_id}", response_model=AccountResponse)
def get_account(account_id: int, db: Db, user: User = Depends(require_user)):
    try:
        return account_response(service.visible_account(db, account_id, user), user)
    except service.ServiceError as error:
        raise fail(error) from error


@router.put("/accounts/{account_id}", response_model=AccountResponse)
def update_account(account_id: int, payload: AccountUpdate, db: Db, user: User = Depends(require_admin)):
    try:
        return account_response(service.update_account(db, account_id, payload, user))
    except service.ServiceError as error:
        raise fail(error) from error


@router.patch("/accounts/{account_id}", response_model=AccountResponse)
def patch_account(account_id: int, payload: AccountUpdate, db: Db, user: User = Depends(require_admin)):
    return update_account(account_id, payload, db, user)


@router.delete("/accounts/{account_id}", response_model=AccountResponse)
def archive_account(account_id: int, db: Db, user: User = Depends(require_admin)):
    try:
        return account_response(service.archive_account(db, account_id, user))
    except service.ServiceError as error:
        raise fail(error) from error


@router.post("/assignments", response_model=AssignmentResponse, status_code=status.HTTP_201_CREATED)
def create_assignment(payload: AssignmentCreate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.create_assignment(db, payload, user)
    except service.ServiceError as error:
        raise fail(error) from error


@router.get("/assignments", response_model=list[AssignmentResponse])
def assignments(db: Db, user: User = Depends(require_user), account_id: int | None = None, user_id: int | None = None):
    try:
        return service.select_account_assignments(db, user, account_id, user_id)
    except service.ServiceError as error:
        raise fail(error) from error


@router.post("/assignments/{assignment_id}/end", response_model=AssignmentResponse)
def end_assignment(assignment_id: int, payload: AssignmentEnd, db: Db, user: User = Depends(require_admin)):
    try:
        return service.end_assignment(db, assignment_id, payload, user)
    except service.ServiceError as error:
        raise fail(error) from error


@router.post("/device-assignments", response_model=DeviceAssignmentResponse, status_code=status.HTTP_201_CREATED)
def create_device_assignment(payload: DeviceAssignmentCreate, db: Db, user: User = Depends(require_admin)):
    try:
        return service.create_device_assignment(db, payload, user)
    except service.ServiceError as error:
        raise fail(error) from error


@router.get("/device-assignments", response_model=list[DeviceAssignmentResponse])
def device_assignments(db: Db, user: User = Depends(require_admin), account_id: int | None = None, device_id: int | None = None):
    return service.list_device_assignments(db, account_id, device_id)


@router.get("/device-assignments/{assignment_id}", response_model=DeviceAssignmentResponse)
def get_device_assignment(assignment_id: int, db: Db, user: User = Depends(require_admin)):
    try:
        return service.get_device_assignment(db, assignment_id)
    except service.ServiceError as error:
        raise fail(error) from error


@router.post("/device-assignments/{assignment_id}/end", response_model=DeviceAssignmentResponse)
def end_device_assignment(assignment_id: int, payload: AssignmentEnd, db: Db, user: User = Depends(require_admin)):
    try:
        return service.end_device_assignment(db, assignment_id, payload, user)
    except service.ServiceError as error:
        raise fail(error) from error
