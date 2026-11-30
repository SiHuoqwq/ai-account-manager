import gzip
import hashlib
import json
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from itertools import groupby
from operator import itemgetter
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.exc import StatementError

from app.db.base import Base, as_shanghai, shanghai_now
from app.features.import_export.storage import audit, directory, lock_data, reset_sequence
from app.models import AuditLog, Session as LoginSession, User


def schema():
    return {t.name: {c.name: str(c.type) for c in t.columns} for t in Base.metadata.sorted_tables}


def describe(path):
    return {"id": path.stem, "created_at": datetime.fromtimestamp(path.stat().st_mtime).astimezone(),
            "bytes": path.stat().st_size}


def list_backups(db):
    return sorted((describe(p) for p in directory(db, "backups").glob("*.gz")),
                  key=lambda item: item["created_at"], reverse=True)


def create(db, actor):
    key = uuid4()
    folder = directory(db, "backups")
    target = folder / f"{key}.gz"
    temp = target.with_suffix(".tmp")
    try:
        lock_data(db)
        audit(db, actor.id, "backup", "backup", f"创建备份 {key}")
        db.flush()
        with gzip.open(temp, "wt", encoding="utf-8") as stream:
            stream.write(json.dumps({"version": 1, "schema": schema()}) + "\n")
            for table in Base.metadata.sorted_tables:
                for row in db.execute(select(table)).mappings():
                    stream.write(json.dumps([table.name, dict(row)], default=str) + "\n")
            stream.write('"完成"\n')
        temp.replace(target)
        db.commit()
    except Exception:
        db.rollback()
        target.unlink(missing_ok=True)
        raise
    finally:
        temp.unlink(missing_ok=True)
    return describe(target)


def decode(table, values):
    if set(values) != set(table.columns.keys()):
        raise ValueError()
    for column in table.columns:
        value = values[column.name]
        if value is None:
            continue
        kind = column.type.python_type
        if kind is datetime:
            values[column.name] = as_shanghai(datetime.fromisoformat(value))
        elif kind is date:
            values[column.name] = date.fromisoformat(value)
        elif kind is Decimal:
            values[column.name] = Decimal(value)
    return values


def snapshot_rows(stream):
    for line in stream:
        item = json.loads(line)
        if item == "完成":
            if stream.read():
                raise ValueError()
            return
        name, values = item
        yield name, decode(Base.metadata.tables[name], values)
    raise ValueError()


def restore_users(db, rows):
    table = User.__table__
    current = dict(db.execute(select(User.id, User.email)).all())
    emails = set(current.values())
    seen = set()
    for _, values in rows:
        user_id, email = values["id"], values["email"]
        if user_id in seen:
            raise ValueError()
        seen.add(user_id)
        if user_id in current and current[user_id] == email:
            profile = {k: values[k] for k in ("name", "department", "job_title", "joined_on")}
            db.execute(table.update().where(table.c.id == user_id).values(**profile))
            continue
        if user_id in current or email in emails:
            raise HTTPException(409, f"员工编号 {user_id} 与当前身份冲突，恢复已回滚")
        if current:
            # Retain the historical FK target without restoring deleted access.
            values.update(is_active=False, password_hash="!", role="employee")
        db.execute(table.insert().values(**values))


def event_key(row):
    event = dict(row)
    del event["id"]
    event["occurred_at"] = as_shanghai(event["occurred_at"]).isoformat()
    return hashlib.sha256(json.dumps(event, sort_keys=True).encode()).digest()


def merge_audits(db, rows):
    table = AuditLog.__table__
    existing = Counter()
    used_ids = set()
    for row in db.execute(select(table)).mappings():
        existing[event_key(row)] += 1
        used_ids.add(row["id"])
    highest = max(used_ids, default=0)
    seen = set()
    for _, values in rows:
        row_id = values["id"]
        if row_id in seen:
            raise ValueError()
        seen.add(row_id)
        key = event_key(values)
        if existing[key]:
            existing[key] -= 1
            continue
        if row_id in used_ids:
            values["id"] = highest + 1
        highest = max(highest, values["id"])
        used_ids.add(values["id"])
        db.execute(table.insert().values(**values))


def restore(db, key, actor):
    path = directory(db, "backups") / f"{key}.gz"
    if not path.is_file():
        raise HTTPException(404, "找不到备份")
    lock_data(db)
    try:
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            if json.loads(stream.readline()) != {"version": 1, "schema": schema()}:
                raise ValueError()
            for table in reversed(Base.metadata.sorted_tables):
                if table not in (User.__table__, AuditLog.__table__):
                    db.execute(table.delete())
            seen_tables = set()
            for name, rows in groupby(snapshot_rows(stream), key=itemgetter(0)):
                if name in seen_tables:
                    raise ValueError()
                seen_tables.add(name)
                table = Base.metadata.tables[name]
                if table is User.__table__:
                    restore_users(db, rows)
                elif table is AuditLog.__table__:
                    merge_audits(db, rows)
                else:
                    for _, values in rows:
                        db.execute(table.insert().values(**values))
        if db.get_bind().dialect.name == "sqlite" and db.execute(text("PRAGMA foreign_key_check")).first():
            raise ValueError()
        for table in Base.metadata.sorted_tables:
            reset_sequence(db, table)
        # Never reactivate a login token revoked since the snapshot was created.
        db.execute(LoginSession.__table__.update().where(LoginSession.revoked_at.is_(None)).values(revoked_at=shanghai_now()))
        restored_actor = db.get(User, actor.id)
        actor_id = actor.id if restored_actor and restored_actor.email == actor.email else None
        audit(db, actor_id, "restore", "backup", f"{actor.email} 恢复备份 {key}")
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except (ValueError, KeyError, TypeError, EOFError, OSError, StatementError) as exc:
        db.rollback()
        raise HTTPException(422, "备份损坏或结构不兼容，恢复已回滚") from exc
    return {"restored": key}
