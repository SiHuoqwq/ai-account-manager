from datetime import date
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.db.base import shanghai_now, shanghai_today
from app.features.accounts.schemas import (
    AccountCreate,
    AccountUpdate,
    AssignmentCreate,
    AssignmentEnd,
    DeviceAssignmentCreate,
    DeviceCreate,
    DeviceUpdate,
    PersonCreate,
    PersonUpdate,
    ToolCreate,
    ToolUpdate,
)
from app.models import Account, AccountAssignment, AccountStatus, AssignmentStatus, AuditLog, Device, DeviceAssignment, DeviceStatus, Subscription, Tool, User, UserRole
from app.auth.service import hash_password


class ServiceError(Exception):
    status_code = 400


class NotFoundError(ServiceError):
    status_code = 404


class ConflictError(ServiceError):
    status_code = 409


class ValidationError(ServiceError):
    status_code = 422


def _audit(db: Session, actor: User, action: str, entity_type: str, entity_id: int | None, before: Any = None, after: Any = None) -> None:
    db.add(
        AuditLog(
            actor_user_id=actor.id,
            occurred_at=shanghai_now(),
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_data=before,
            after_data=after,
        )
    )


def _user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found")
    return user


def _tool(db: Session, tool_id: int) -> Tool:
    tool = db.get(Tool, tool_id)
    if tool is None:
        raise NotFoundError("Tool not found")
    return tool


def _account(db: Session, account_id: int) -> Account:
    account = db.scalar(
        select(Account)
        .where(Account.id == account_id)
        .options(selectinload(Account.assignments), selectinload(Account.device_assignments), selectinload(Account.tool))
    )
    if account is None:
        raise NotFoundError("Account not found")
    return account


def _active_assignment(assignment: AccountAssignment, check_date: date | None = None) -> bool:
    return assignment.active_on(check_date or shanghai_today())


def _active_device_assignment(assignment: DeviceAssignment, check_date: date | None = None) -> bool:
    return assignment.active_on(check_date or shanghai_today())


def _effective_assignment(assignment: AccountAssignment, check_date: date | None = None) -> bool:
    current_date = check_date or shanghai_today()
    return assignment.status == AssignmentStatus.ACTIVE and (
        assignment.end_date is None or assignment.end_date >= current_date
    )


def account_snapshot(account: Account) -> dict[str, Any]:
    return {
        "id": account.id,
        "tool_id": account.tool_id,
        "registered_name": account.name,
        "identifier": account.identifier,
        "status": account.status.value,
        "shared": account.is_shared,
        "opened_by_user_id": account.opened_by_user_id,
        "owner_user_id": account.owner_user_id,
        "notes": account.notes,
    }


def serialize_account(account: Account, check_date: date | None = None, viewer: User | None = None) -> dict[str, Any]:
    current_date = check_date or shanghai_today()
    employee = viewer if viewer and viewer.role != UserRole.ADMIN else None
    active_users = [
        assignment.user_id for assignment in account.assignments
        if _active_assignment(assignment, current_date) and (employee is None or employee.id == assignment.user_id)
    ]
    active_devices = [
        assignment.device_id for assignment in account.device_assignments
        if _active_device_assignment(assignment, current_date)
        and (employee is None or assignment.device.user_id in (None, employee.id))
    ]
    return {
        **account_snapshot(account),
        "notes": None if employee else account.notes,
        "name": account.name,
        "shared": account.is_shared,
        "tool_name": account.tool.name,
        "active_user_ids": active_users,
        "active_device_ids": active_devices,
        "archived_at": account.archived_at,
    }


def visible_account(db: Session, account_id: int, user: User) -> Account:
    account = _account(db, account_id)
    if user.role == UserRole.ADMIN:
        return account
    if account.status != AccountStatus.ACTIVE or not any(
        assignment.user_id == user.id and _active_assignment(assignment) for assignment in account.assignments
    ):
        raise NotFoundError("Account not found")
    return account


def list_accounts(db: Session, user: User, tool_id: int | None = None, status: AccountStatus | None = None, owner_user_id: int | None = None, search: str | None = None) -> list[Account]:
    statement = select(Account).options(selectinload(Account.assignments), selectinload(Account.device_assignments), selectinload(Account.tool)).order_by(Account.id)
    if tool_id is not None:
        statement = statement.where(Account.tool_id == tool_id)
    if status is not None:
        statement = statement.where(Account.status == status)
    if owner_user_id is not None:
        statement = statement.where(Account.owner_user_id == owner_user_id)
    if search:
        term = f"%{search}%"
        statement = statement.where(or_(Account.name.ilike(term), Account.identifier.ilike(term)))
    if user.role != UserRole.ADMIN:
        statement = statement.where(Account.status == AccountStatus.ACTIVE).where(
            Account.assignments.any(
                and_(
                    AccountAssignment.user_id == user.id,
                    AccountAssignment.status == "active",
                    AccountAssignment.start_date <= shanghai_today(),
                    or_(AccountAssignment.end_date.is_(None), AccountAssignment.end_date >= shanghai_today()),
                )
            )
        )
    return list(db.scalars(statement).unique().all())


def create_tool(db: Session, payload: ToolCreate, actor: User) -> Tool:
    if db.scalar(select(Tool).where(Tool.name == payload.name)) is not None:
        raise ConflictError("Tool name already exists")
    tool = Tool(**payload.model_dump())
    db.add(tool)
    db.flush()
    _audit(db, actor, "create", "tool", tool.id, after={"name": tool.name, "vendor": tool.vendor})
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError("Tool name already exists") from error
    db.refresh(tool)
    return tool


def list_tools(db: Session) -> list[Tool]:
    return list(db.scalars(select(Tool).where(Tool.archived_at.is_(None)).order_by(Tool.id)).all())


def update_tool(db: Session, tool_id: int, payload: ToolUpdate, actor: User) -> Tool:
    tool = _tool(db, tool_id)
    values = payload.model_dump(exclude_unset=True)
    if "name" in values and db.scalar(select(Tool).where(Tool.name == values["name"], Tool.id != tool.id)) is not None:
        raise ConflictError("Tool name already exists")
    before = {"name": tool.name, "vendor": tool.vendor, "is_active": tool.is_active}
    for key, value in values.items():
        setattr(tool, key, value)
    _audit(db, actor, "update", "tool", tool.id, before=before, after={"name": tool.name, "vendor": tool.vendor, "is_active": tool.is_active})
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError("Tool name already exists") from error
    db.refresh(tool)
    return tool


def create_person(db: Session, payload: PersonCreate, actor: User) -> User:
    normalized_email = str(payload.email).lower()
    if db.scalar(select(User).where(User.email == normalized_email)) is not None:
        raise ConflictError("Email already exists")
    values = payload.model_dump(exclude={"password"})
    values["email"] = normalized_email
    values["password_hash"] = hash_password(payload.password)
    person = User(**values)
    db.add(person)
    db.flush()
    _audit(db, actor, "create", "user", person.id, after={"email": person.email, "role": person.role.value})
    db.commit()
    db.refresh(person)
    return person


def list_people(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.id)).all())


def update_person(db: Session, user_id: int, payload: PersonUpdate, actor: User) -> User:
    person = _user(db, user_id)
    before = {"is_active": person.is_active, "role": person.role.value, "name": person.name}
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(person, key, value)
    _audit(db, actor, "update", "user", person.id, before=before, after={"is_active": person.is_active, "role": person.role.value, "name": person.name})
    db.commit()
    db.refresh(person)
    return person


def create_account(db: Session, payload: AccountCreate, actor: User) -> Account:
    tool = _tool(db, payload.tool_id)
    if payload.owner_user_id is not None:
        _user(db, payload.owner_user_id)
    account = Account(
        tool=tool,
        name=payload.registered_name,
        identifier=payload.identifier,
        status=payload.status,
        owner_user_id=payload.owner_user_id,
        opened_by_user_id=actor.id,
        is_shared=payload.shared,
        notes=payload.notes,
    )
    db.add(account)
    db.flush()
    _audit(db, actor, "create", "account", account.id, after=account_snapshot(account))
    db.commit()
    return _account(db, account.id)


def update_account(db: Session, account_id: int, payload: AccountUpdate, actor: User) -> Account:
    account = _account(db, account_id)
    if account.status != AccountStatus.ACTIVE or account.archived_at is not None:
        raise ValidationError("Cannot update an inactive or archived account")
    before = account_snapshot(account)
    values = payload.model_dump(exclude_unset=True)
    if "tool_id" in values:
        account.tool_id = values.pop("tool_id")
        _tool(db, account.tool_id)
    if "registered_name" in values:
        account.name = values.pop("registered_name")
    owner_user_id = values.pop("owner_user_id", account.owner_user_id)
    if owner_user_id is not None:
        _user(db, owner_user_id)
    shared = values.pop("shared", account.is_shared)
    effective_count = sum(_effective_assignment(item) for item in account.assignments)
    if effective_count >= 2:
        shared = True
    if shared and owner_user_id is None:
        raise ValidationError("Shared accounts require a responsible owner")
    account.owner_user_id = owner_user_id
    account.is_shared = shared
    for key, value in values.items():
        setattr(account, key, value)
    _audit(db, actor, "update", "account", account.id, before=before, after=account_snapshot(account))
    db.commit()
    return _account(db, account.id)


def archive_account(db: Session, account_id: int, actor: User) -> Account:
    account = _account(db, account_id)
    before = account_snapshot(account)
    account.status = AccountStatus.ARCHIVED
    account.archived_at = shanghai_now()
    _audit(db, actor, "state_change", "account", account.id, before=before, after=account_snapshot(account))
    db.commit()
    return _account(db, account.id)


def create_assignment(db: Session, payload: AssignmentCreate, actor: User) -> AccountAssignment:
    account = _account(db, payload.account_id)
    user = _user(db, payload.user_id)
    if account.status != AccountStatus.ACTIVE:
        raise ValidationError("Cannot assign an inactive or archived account")
    if payload.status == AssignmentStatus.ACTIVE:
        existing_effective = sum(_effective_assignment(item) for item in account.assignments)
        if account.is_shared or existing_effective >= 1:
            if account.owner_user_id is None:
                raise ValidationError("Shared accounts require a responsible owner")
            account.is_shared = True
    assignment = AccountAssignment(**payload.model_dump())
    db.add(assignment)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError("Active account assignment already exists") from error
    _audit(db, actor, "bind", "account_assignment", assignment.id, after={"account_id": account.id, "user_id": user.id, "start_date": str(assignment.start_date)})
    db.commit()
    db.refresh(assignment)
    return assignment


def end_assignment(db: Session, assignment_id: int, payload: AssignmentEnd, actor: User) -> AccountAssignment:
    assignment = db.get(AccountAssignment, assignment_id)
    if assignment is None:
        raise NotFoundError("Assignment not found")
    if payload.end_date < assignment.start_date:
        raise ValidationError("end_date must be on or after start_date")
    before = {"status": assignment.status.value, "end_date": str(assignment.end_date) if assignment.end_date else None}
    assignment.status = "ended"
    assignment.end_date = payload.end_date
    if payload.notes is not None:
        assignment.notes = payload.notes
    _audit(db, actor, "unbind", "account_assignment", assignment.id, before=before, after={"status": "ended", "end_date": str(assignment.end_date)})
    db.commit()
    db.refresh(assignment)
    return assignment


def select_account_assignments(db: Session, user: User, account_id: int | None = None, user_id: int | None = None) -> list[AccountAssignment]:
    statement = select(AccountAssignment).order_by(AccountAssignment.id)
    if user.role != UserRole.ADMIN:
        today = shanghai_today()
        statement = statement.join(Account).where(
            AccountAssignment.user_id == user.id,
            Account.status == AccountStatus.ACTIVE,
            AccountAssignment.status == AssignmentStatus.ACTIVE,
            AccountAssignment.start_date <= today,
            or_(AccountAssignment.end_date.is_(None), AccountAssignment.end_date >= today),
        )
    elif user_id is not None:
        statement = statement.where(AccountAssignment.user_id == user_id)
    if account_id is not None:
        if user.role != UserRole.ADMIN:
            visible_account(db, account_id, user)
        statement = statement.where(AccountAssignment.account_id == account_id)
    return list(db.scalars(statement).all())


def create_device(db: Session, payload: DeviceCreate, actor: User) -> Device:
    if db.scalar(select(Device).where(Device.device_number == payload.device_number)) is not None:
        raise ConflictError("Device number already exists")
    if payload.user_id is not None:
        _user(db, payload.user_id)
    device = Device(**payload.model_dump())
    db.add(device)
    db.flush()
    _audit(db, actor, "create", "device", device.id, after={"device_number": device.device_number, "user_id": device.user_id})
    db.commit()
    db.refresh(device)
    return device


def list_devices(db: Session, user: User) -> list[Device]:
    statement = select(Device).where(Device.archived_at.is_(None)).options(selectinload(Device.assignments)).order_by(Device.id)
    devices = list(db.scalars(statement).unique().all())
    if user.role == UserRole.ADMIN:
        return devices
    visible_accounts = list_accounts(db, user)
    visible_ids = {account.id for account in visible_accounts}
    return [
        device
        for device in devices
        if device.user_id == user.id
        or (device.user_id is None and any(
            assignment.account_id in visible_ids and _active_device_assignment(assignment) for assignment in device.assignments
        ))
    ]


def update_device(db: Session, device_id: int, payload: DeviceUpdate, actor: User) -> Device:
    device = db.get(Device, device_id)
    if device is None:
        raise NotFoundError("Device not found")
    if device.status != DeviceStatus.ACTIVE or device.archived_at is not None:
        raise ValidationError("Cannot update an inactive or archived device")
    if payload.user_id is not None:
        _user(db, payload.user_id)
    before = {"name": device.name, "status": device.status.value, "user_id": device.user_id}
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(device, key, value)
    _audit(db, actor, "update", "device", device.id, before=before, after={"name": device.name, "status": device.status.value, "user_id": device.user_id})
    db.commit()
    db.refresh(device)
    return device


def create_device_assignment(db: Session, payload: DeviceAssignmentCreate, actor: User) -> DeviceAssignment:
    account = _account(db, payload.account_id)
    device = db.get(Device, payload.device_id)
    if device is None:
        raise NotFoundError("Device not found")
    if account.status != AccountStatus.ACTIVE or account.archived_at is not None:
        raise ValidationError("Cannot assign a device to an inactive or archived account")
    if device.status != DeviceStatus.ACTIVE or device.archived_at is not None:
        raise ValidationError("Cannot assign an inactive or archived device")
    assignment = DeviceAssignment(**payload.model_dump())
    db.add(assignment)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError("Active device assignment already exists") from error
    _audit(db, actor, "bind", "device_assignment", assignment.id, after={"account_id": account.id, "device_id": device.id})
    db.commit()
    db.refresh(assignment)
    return assignment


def list_device_assignments(db: Session, account_id: int | None = None, device_id: int | None = None) -> list[DeviceAssignment]:
    statement = select(DeviceAssignment).order_by(DeviceAssignment.id)
    if account_id is not None:
        statement = statement.where(DeviceAssignment.account_id == account_id)
    if device_id is not None:
        statement = statement.where(DeviceAssignment.device_id == device_id)
    return list(db.scalars(statement).all())


def get_device_assignment(db: Session, assignment_id: int) -> DeviceAssignment:
    assignment = db.get(DeviceAssignment, assignment_id)
    if assignment is None:
        raise NotFoundError("Device assignment not found")
    return assignment


def end_device_assignment(db: Session, assignment_id: int, payload: AssignmentEnd, actor: User) -> DeviceAssignment:
    assignment = db.get(DeviceAssignment, assignment_id)
    if assignment is None:
        raise NotFoundError("Device assignment not found")
    if payload.end_date < assignment.start_date:
        raise ValidationError("end_date must be on or after start_date")
    before = {"status": assignment.status.value, "end_date": str(assignment.end_date) if assignment.end_date else None}
    assignment.status = "ended"
    assignment.end_date = payload.end_date
    if payload.notes is not None:
        assignment.notes = payload.notes
    _audit(db, actor, "unbind", "device_assignment", assignment.id, before=before, after={"status": "ended", "end_date": str(assignment.end_date)})
    db.commit()
    db.refresh(assignment)
    return assignment
