import hashlib
import os
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.db.base import Base, shanghai_now
from app.models import AuditLog


def directory(db: Session, kind: str) -> Path:
    namespace = hashlib.sha256(str(db.get_bind().url).encode()).hexdigest()[:24]
    root = Path(os.environ.get("AI_DATA_STORAGE", "data/private"))
    path = root / namespace / kind
    path.mkdir(parents=True, mode=0o700, exist_ok=True)
    return path


def lock_data(db: Session):
    # Begin explicitly on SQLite so releasing a row savepoint cannot commit the batch.
    if db.get_bind().dialect.name == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))
    else:
        names = ", ".join(table.name for table in Base.metadata.sorted_tables)
        db.execute(text(f"LOCK TABLE {names} IN SHARE ROW EXCLUSIVE MODE"))


def reset_sequence(db: Session, table):
    column = table.autoincrement_column
    if column is not None and db.get_bind().dialect.name == "postgresql":
        sequence = db.scalar(text("SELECT pg_get_serial_sequence(:name, :column)"), {"name": table.name, "column": column.name})
        if sequence:
            next_id = 1 + (db.scalar(select(func.max(column))) or 0)
            db.execute(text(f"ALTER SEQUENCE {sequence} RESTART WITH {next_id}"))


def audit(db, actor_id, action, entity, summary, entity_id=None, before=None, after=None):
    db.add(AuditLog(actor_user_id=actor_id, occurred_at=shanghai_now(), action=action,
                    entity_type=entity, entity_id=entity_id, summary=summary,
                    before_data=before, after_data=after))
