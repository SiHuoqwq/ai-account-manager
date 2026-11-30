from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin, require_user
from app.db.base import shanghai_now
from app.db.session import get_db
from app.features.accounts.service import ServiceError, _audit, visible_account
from app.models import AccountRequest, LifecycleTask, Tool, User
from app.models.lifecycle_task import OnboardingTemplate

from . import service
from .schemas import NewRequest, NewTask, RequestUpdate, Start, TaskUpdate, Template

router = APIRouter(prefix="/api/workflows", tags=["workflows"])
Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_admin)]
Actor = Annotated[User, Depends(require_user)]


def commit(db):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "记录已发生变更，请刷新后重试") from exc


@router.get("/templates")
def templates(db: Db, actor: Admin):
    return list(db.scalars(select(OnboardingTemplate).order_by(OnboardingTemplate.job_title)))


@router.put("/templates")
def save_template(data: Template, db: Db, actor: Admin):
    for key in data.tool_ids:
        tool = service.record(db, Tool, key)
        service.check(tool.is_active and not tool.archived_at, "请选择在用工具")
    row = db.get(OnboardingTemplate, data.job_title) or OnboardingTemplate(job_title=data.job_title)
    row.tool_ids = list(dict.fromkeys(data.tool_ids))
    db.add(row)
    _audit(db, actor, "update", "onboarding_template", None, after={"job_title": row.job_title, "tool_ids": row.tool_ids})
    commit(db)
    return row


@router.post("/onboarding/{user_id}")
def onboarding(user_id: int, data: Start, db: Db, actor: Admin):
    rows = service.start_run(db, actor, user_id, "onboarding", data)
    commit(db)
    return rows


@router.post("/offboarding/{user_id}")
def offboarding(user_id: int, data: Start, db: Db, actor: Admin):
    rows = service.start_run(db, actor, user_id, "offboarding", data)
    commit(db)
    return rows


@router.get("/tasks")
def tasks(db: Db, actor: Actor):
    query = select(LifecycleTask).order_by(LifecycleTask.id.desc())
    if actor.role != "admin":
        query = query.where(LifecycleTask.action == "confirm", LifecycleTask.user_id == actor.id)
    return list(db.scalars(query))


@router.post("/tasks", status_code=201)
def create_task(data: NewTask, db: Db, actor: Admin):
    row = service.create_task(db, actor, data)
    commit(db)
    return row


@router.patch("/tasks/{task_id}")
def update_task(task_id: int, data: TaskUpdate, db: Db, actor: Actor):
    row = service.change_task(db, actor, task_id, data)
    commit(db)
    return row


@router.get("/requests")
def requests(db: Db, actor: Actor):
    query = select(AccountRequest).order_by(AccountRequest.id.desc())
    if actor.role != "admin":
        query = query.where(AccountRequest.submitted_by_user_id == actor.id)
    return list(db.scalars(query))


@router.post("/requests", status_code=201)
def submit_request(data: NewRequest, db: Db, actor: Actor):
    if data.account_id is not None:
        try:
            visible_account(db, data.account_id, actor)
        except ServiceError as exc:
            raise HTTPException(404, "找不到该账号") from exc
    row = AccountRequest(submitted_by_user_id=actor.id, **data.model_dump())
    db.add(row)
    db.flush()
    _audit(db, actor, "create", "account_request", row.id, after={"request_type": row.request_type})
    commit(db)
    return row


@router.patch("/requests/{request_id}")
def process_request(request_id: int, data: RequestUpdate, db: Db, actor: Admin):
    row = service.record(db, AccountRequest, request_id)
    previous = row.status
    if previous not in ("submitted", "in_progress"):
        raise HTTPException(409, "申请已结束")
    service.check(data.status != "submitted", "无效的状态变更")
    handler = service.active_user(db, data.processed_by_user_id or row.processed_by_user_id or actor.id)
    service.check(handler.role == "admin", "请选择管理员处理申请")
    row.status = data.status
    row.processed_by_user_id = handler.id
    if data.processing_notes:
        row.processing_notes = data.processing_notes
    if data.status != "in_progress":
        service.check(row.processing_notes, "请填写处理结果")
        row.completed_at = shanghai_now()
    _audit(db, actor, "update", "account_request", row.id, before={"status": previous},
           after={"status": row.status, "processed_by_user_id": handler.id})
    commit(db)
    return row
