from datetime import date, datetime, time, timedelta
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.db.base import as_shanghai
from app.features.backups.router import Admin, Confirmation, Db, router as backup_router
from app.models import AuditLog, User
from . import service
from .storage import audit, directory
from .templates import SHEETS, workbook

router = APIRouter(prefix="/api/settings", tags=["数据管理"])
router.include_router(backup_router)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ImportConfirmation(Confirmation):
    token: UUID


async def uploaded_book(request: Request):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > service.MAX_BYTES:
            raise HTTPException(413, "文件超过 5 MB")
        data.extend(chunk)
    return bytes(data)


@router.get("/template")
def template(admin: Admin):
    return Response(workbook(), media_type=XLSX, headers={
        "Content-Disposition": 'attachment; filename="import-template.xlsx"'})


@router.get("/export")
def export(db: Db, admin: Admin, scope: str | None = None):
    if scope and scope not in {s.title for s in SHEETS}:
        raise HTTPException(422, "导出范围无效")
    path = directory(db, "exports") / f"{uuid4()}.xlsx"
    try:
        path.write_bytes(workbook(db, scope))
        audit(db, admin.id, "export", "excel", f"导出{scope or '全部工作表'}", after={"scope": scope or "全部"})
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return FileResponse(path, media_type=XLSX, filename="accounts-export.xlsx",
                        headers={"Cache-Control": "no-store"})


@router.post("/import/preview")
def preview(db: Db, admin: Admin, data: bytes = Depends(uploaded_book)):
    return service.preview(db, data, admin.id)


@router.post("/import/confirm")
def confirm(payload: ImportConfirmation, db: Db, admin: Admin):
    if not payload.confirmed:
        raise HTTPException(422, "请确认导入差异")
    return service.confirm(db, payload.token, admin.id)


@router.get("/audits")
def audits(db: Db, admin: Admin, operator: int | None = None, entity: str | None = None,
           start: date | None = None, end: date | None = None, offset: int = Query(0, ge=0)):
    query = select(AuditLog, User.email).outerjoin(User, AuditLog.actor_user_id == User.id)
    if operator is not None:
        query = query.where(AuditLog.actor_user_id == operator)
    if entity:
        query = query.where(AuditLog.entity_type == entity)
    if start and end and end < start:
        raise HTTPException(422, "结束日期早于开始日期")
    if start:
        query = query.where(AuditLog.occurred_at >= as_shanghai(datetime.combine(start, time.min)))
    if end and end < date.max:
        query = query.where(AuditLog.occurred_at < as_shanghai(datetime.combine(end + timedelta(days=1), time.min)))
    result = db.execute(query.order_by(AuditLog.occurred_at.desc(), AuditLog.id.desc()).offset(offset).limit(100))
    return [{"id": log.id, "actor": email, "actor_id": log.actor_user_id, "time": as_shanghai(log.occurred_at),
             "action": log.action, "entity": log.entity_type, "entity_id": log.entity_id,
             "summary": log.summary, "before": log.before_data, "after": log.after_data} for log, email in result]
