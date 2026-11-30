import hashlib
import json
import time
from datetime import date
from decimal import Decimal
from io import BytesIO
from uuid import UUID, uuid4
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException
from openpyxl import load_workbook
from pydantic import PositiveInt, TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import DataError, IntegrityError

from app.db.base import shanghai_today
from app.models import Account, AccountAssignment, Device, DeviceAssignment, Subscription, Tool, User
from .storage import audit, directory, lock_data, reset_sequence
from .templates import SHEETS

MAX_BYTES = 5 * 1024 * 1024
REFERENCES = {"tool_id": Tool, "account_id": Account, "device_id": Device,
              "owner_user_id": User, "user_id": User}


def read_book(data):
    try:
        with ZipFile(BytesIO(data)) as archive:
            if len(archive.infolist()) > 200 or sum(i.file_size for i in archive.infolist()) > MAX_BYTES * 8:
                raise ValueError()
        return load_workbook(BytesIO(data), read_only=True, keep_links=False)
    except Exception as exc:
        raise HTTPException(422, "工作簿损坏或超出大小限制") from exc


def display(sheet, record):
    result = {}
    for field, label in sheet.fields.items():
        value = getattr(record, sheet.attr(field))
        if isinstance(value, (date, Decimal)):
            value = str(value)
        result[label] = value
    return result


def find_record(db, sheet, values, row_id):
    by_id = db.get(sheet.model, row_id) if row_id else None
    if not all(key in values for key in sheet.keys):
        return by_id
    statement = select(sheet.model)
    for key in sheet.keys:
        typed = TypeAdapter(sheet.schema.model_fields[key].annotation).validate_python(values[key])
        statement = statement.where(getattr(sheet.model, sheet.attr(key)) == typed)
    matches = db.scalars(statement.limit(2)).all()
    if by_id and by_id in matches:
        return by_id
    if len(matches) > 1 or (matches and row_id and matches[0].id != row_id):
        raise ValueError("业务标识与编号冲突，请核对记录")
    return matches[0] if matches else by_id


def validate_relations(db, model, values, record):
    refs = {}
    for key, target in REFERENCES.items():
        if values.get(key) is not None:
            ref = db.get(target, values[key])
            if ref is None:
                raise ValueError(f"关联记录不存在（编号 {values[key]}）")
            refs[key] = ref
    if record and (getattr(record, "archived_at", None) or
                   (model in (Account, Device, Subscription) and record.status != "active")):
        raise ValueError("无法修改已停用或归档的记录")
    if model in (Subscription, AccountAssignment, DeviceAssignment) and refs["account_id"].status != "active":
        raise ValueError("关联账号已停用")
    if model is DeviceAssignment and refs["device_id"].status != "active":
        raise ValueError("关联设备已停用")
    if model in (Account, AccountAssignment):
        account = record if model is Account else refs["account_id"]
        if account is None:
            return
        count = db.scalar(select(func.count()).select_from(AccountAssignment).where(
            AccountAssignment.account_id == account.id, AccountAssignment.status == "active",
            (AccountAssignment.end_date.is_(None) | (AccountAssignment.end_date >= shanghai_today())),
            AccountAssignment.id != (record.id if record and model is AccountAssignment else 0),
        ))
        if model is Account and count >= 2 and not values["shared"]:
            raise ValueError("多员工账号须设为共享账号并指定负责人")
        if model is AccountAssignment and count and values["status"] == "active" and not account.is_shared:
            raise ValueError("请先将多员工账号设为共享账号并指定负责人")


def process_row(db, sheet, cells, headers, actor_id, seen):
    if any(cell.value is not None for cell in cells[len(headers):]):
        raise ValueError("数据行含无表头的字段")
    if any(cell.data_type in ("f", "e") for cell in cells):
        raise ValueError("请使用值，移除公式或错误单元格")
    values = {key: cell.value for key, cell in zip(headers, cells) if cell.value is not None}
    row_id = TypeAdapter(PositiveInt).validate_python(values.pop("id")) if "id" in values else None
    if sheet.model is User and "email" in values:
        values["email"] = str(values["email"]).strip().lower()
    record = find_record(db, sheet, values, row_id)
    original = display(sheet, record) if record else {}
    previous = {k: getattr(record, sheet.attr(k)) for k in sheet.fields} if record else {}
    payload = sheet.schema.model_validate(previous | values).model_dump(include=set(sheet.fields))
    if sheet.model is User and "left_on" in values:
        if record is None or record.is_active or payload["left_on"] != record.left_on:
            raise ValueError("离职日期由任务中心管理，请通过离职流程处理")
    if record is None:
        row_id = row_id or (db.scalar(select(func.max(sheet.model.id))) or 0) + 1
    else:
        row_id = record.id
    if row_id in seen:
        raise ValueError("工作表中重复出现同一记录")
    changed = record is None or payload != previous
    if changed:
        validate_relations(db, sheet.model, payload, record)
    if record is None:
        record = sheet.model(id=row_id)
        if sheet.model is User:
            record.password_hash = "!"  # Imported employees have no login credential.
        if sheet.model is Account:
            record.opened_by_user_id = actor_id
        db.add(record)
    if changed:
        for key, value in payload.items():
            setattr(record, sheet.attr(key), value)
        db.flush()
    seen.add(row_id)
    return {"id": row_id, "action": ("create" if not original else "update") if changed else "unchanged",
            "before": original, "after": display(sheet, record)}


def evaluate(db, book, actor_id):
    rows, errors = [], []
    for title in set(book.sheetnames) - {s.title for s in SHEETS}:
        errors.append({"sheet": title, "row": 1, "message": "未知工作表"})
    for sheet in SHEETS:
        if sheet.title not in book:
            continue
        page = book[sheet.title]
        if (page.max_row or 0) > 10001 or (page.max_column or 0) > 32:
            raise HTTPException(422, "每张表最多允许一万行数据和三十二列")
        page.reset_dimensions()
        iterator = page.iter_rows()
        header = [cell.value for cell in next(iterator, ())]
        labels = {"编号": "id", **{label: key for key, label in sheet.fields.items()}}
        if not header or len(set(header)) != len(header) or any(h not in labels for h in header):
            errors.append({"sheet": sheet.title, "row": 1, "message": "表头缺失、重复或含模板以外的字段"})
            continue
        headers = [labels[h] for h in header]
        seen = set()
        for index, cells in enumerate(iterator, 2):
            if index > 10001 or len(cells) > 32:
                raise HTTPException(422, "数据范围超过模板限制")
            if all(c.value is None for c in cells):
                continue
            location = {"sheet": sheet.title, "row": index}
            try:
                with db.begin_nested():
                    row = process_row(db, sheet, cells, headers, actor_id, seen)
                rows.append(location | row)
            except ValidationError as exc:
                fields = [sheet.fields.get(str(e["loc"][0]), "记录") if e["loc"] else "记录"
                          for e in exc.errors()]
                message = "请检查必填项、格式和取值：" + "、".join(fields)
                errors.append(location | {"message": message})
            except (IntegrityError, DataError):
                errors.append(location | {"message": "数据重复或超出字段限制"})
            except ValueError as exc:
                errors.append(location | {"message": str(exc)})
    return {"rows": rows, "errors": errors}


def inspect_batch(db, data, actor_id):
    book = read_book(data)
    try:
        lock_data(db)
        return evaluate(db, book, actor_id)
    except (ParseError, BadZipFile, IndexError, KeyError, ValueError) as exc:
        raise HTTPException(422, "工作表内容损坏，请重新保存文件") from exc
    finally:
        book.close()


def fingerprint(report):
    return hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest()


def preview(db, data, actor_id):
    try:
        report = inspect_batch(db, data, actor_id)
    finally:
        db.rollback()
    token = None
    if not report["errors"] and report["rows"]:
        token = uuid4()
        folder = directory(db, "previews")
        for expired in folder.glob("*.xlsx"):
            try:
                if expired.stat().st_mtime < time.time() - 1800:
                    expired.unlink(missing_ok=True)
            except FileNotFoundError:
                continue
        (folder / f"{actor_id}-{token}-{fingerprint(report)}.xlsx").write_bytes(data)
    return report | {"token": token}


def confirm(db, token: UUID, actor_id):
    folder = directory(db, "previews")
    files = list(folder.glob(f"{actor_id}-{token}-*.xlsx"))
    try:
        if not files or files[0].stat().st_mtime < time.time() - 1800:
            raise FileNotFoundError()
        path = files[0]
        data = path.read_bytes()
    except FileNotFoundError as exc:
        raise HTTPException(409, "预览已失效，请重新上传") from exc
    report = inspect_batch(db, data, actor_id)
    if report["errors"] or not path.stem.endswith(fingerprint(report)):
        db.rollback()
        raise HTTPException(409, "数据已变更，请重新预览")
    created = set()
    for row in report["rows"]:
        if row["action"] == "unchanged":
            continue
        sheet = next(s for s in SHEETS if s.title == row["sheet"])
        if row["action"] == "create":
            created.add(sheet.model.__table__)
        audit(db, actor_id, "import", sheet.model.__tablename__.removesuffix("s"), f"导入{sheet.title}第{row['row']}行",
              row["id"], row["before"], row["after"])
    for table in created:
        reset_sequence(db, table)
    db.commit()
    path.unlink(missing_ok=True)
    return {"count": sum(r["action"] != "unchanged" for r in report["rows"])}
