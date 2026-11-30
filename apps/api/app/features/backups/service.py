import gzip
import json
from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.exc import StatementError

from app.db.base import Base, as_shanghai, shanghai_now
from app.features.import_export.storage import audit, directory, lock_data, reset_sequence
from app.models import Session as LoginSession, User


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
                db.execute(table.delete())
            for line in stream:
                item = json.loads(line)
                if item == "完成":
                    if stream.read():
                        raise ValueError()
                    break
                name, values = item
                table = Base.metadata.tables[name]
                db.execute(table.insert().values(**decode(table, values)))
            else:
                raise ValueError()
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
    except (ValueError, KeyError, TypeError, EOFError, OSError, StatementError) as exc:
        db.rollback()
        raise HTTPException(422, "备份损坏或结构不兼容，恢复已回滚") from exc
    return {"restored": key}
