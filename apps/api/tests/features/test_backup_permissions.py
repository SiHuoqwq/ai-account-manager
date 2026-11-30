from datetime import date, timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.base import shanghai_now
from app.models import AuditLog, Session as LoginSession, Tool, User
from transfer_fixtures import transfer_api


def test_backup_roundtrip(transfer_api):
    client, engine, _, _ = transfer_api
    with Session(engine) as db:
        db.add(Tool(id=30, name="原始工具", vendor="厂商"))
        db.commit()
    backup = client.post("/api/settings/backups").json()
    assert backup["id"] in [b["id"] for b in client.get("/api/settings/backups").json()]
    with Session(engine) as db:
        db.get(Tool, 30).vendor = "已修改"
        db.commit()
    url = f"/api/settings/backups/{backup['id']}/restore"
    assert client.post(url, json={"confirmed": False}).status_code == 422
    with Session(engine) as db:
        assert db.get(Tool, 30).vendor == "已修改"
    assert client.post(url, json={"confirmed": True}).status_code == 200
    with Session(engine) as db:
        assert db.get(Tool, 30).vendor == "厂商"
        assert db.scalar(select(User.password_hash)) == "private-hash"
        tool = Tool(name="恢复后新增", vendor="厂商")
        db.add(tool)
        db.commit()
        assert tool.id > 30
    logs = client.get("/api/settings/audits", params={"operator": 1, "entity": "backup"}).json()
    assert [log["action"] for log in logs][:2] == ["restore", "backup"]


def test_damaged_backup_rolls_back(transfer_api, tmp_path):
    client, engine, _, _ = transfer_api
    backup = client.post("/api/settings/backups").json()
    path, = (tmp_path / "storage").rglob(backup["id"] + ".gz")
    path.write_bytes(path.read_bytes()[:-8])
    with Session(engine) as db:
        db.add(Tool(name="保留此记录", vendor="厂商"))
        db.commit()
    response = client.post(f"/api/settings/backups/{backup['id']}/restore", json={"confirmed": True})
    assert response.status_code == 422
    with Session(engine) as db:
        assert db.scalar(select(Tool.name)) == "保留此记录"
    assert client.get("/api/settings/audits", params={"end": "2000-01-01"}).json() == []


def test_employee_denied(transfer_api):
    client, _, current, staff = transfer_api
    backup = client.post("/api/settings/backups").json()
    current[0] = staff
    for path in ["template", "export", "audits", "backups"]:
        assert client.get("/api/settings/" + path).status_code == 403
    for path in ["import/preview", "import/confirm", "backups", f"backups/{backup['id']}/restore"]:
        assert client.post("/api/settings/" + path, json={"confirmed": True}).status_code == 403


def test_restore_preserves_current_security_and_retires_missing_users(transfer_api):
    client, engine, _, staff = transfer_api
    now = shanghai_now()
    with Session(engine) as db:
        db.get(User, staff.id).role = "admin"
        db.add(User(id=10, email="removed@example.com", role="admin", password_hash="removed-password"))
        db.add(LoginSession(user_id=staff.id, token_hash="old", expires_at=now + timedelta(days=1),
                            created_at=now, last_seen_at=now))
        db.commit()
    backup = client.post("/api/settings/backups").json()
    with Session(engine) as db:
        employee = db.get(User, staff.id)
        employee.is_active = False
        employee.left_on = date(2026, 11, 1)
        employee.role = "employee"
        employee.password_hash = "rotated"
        db.delete(db.get(User, 10))
        db.add(User(id=11, email="later@example.com", password_hash="later"))
        db.commit()
    assert client.post(f"/api/settings/backups/{backup['id']}/restore", json={"confirmed": True}).status_code == 200
    with Session(engine) as db:
        employee = db.get(User, staff.id)
        assert (employee.is_active, employee.role, employee.password_hash, employee.left_on) == (
            False, "employee", "rotated", date(2026, 11, 1))
        removed = db.get(User, 10)
        assert not removed.is_active and removed.role == "employee" and removed.password_hash != "removed-password"
        assert db.get(User, 11).password_hash == "later"
        assert not db.scalars(select(LoginSession).where(LoginSession.revoked_at.is_(None))).all()


def test_restore_merges_events_with_colliding_ids_and_keeps_actor(transfer_api):
    client, engine, _, _ = transfer_api
    backup = client.post("/api/settings/backups").json()
    with Session(engine) as db:
        history = db.scalar(select(AuditLog))
        db.add(User(id=12, email="later@example.com", password_hash="later"))
        db.flush()
        history.action = "export"
        history.actor_user_id = 12
        live_event_id = history.id
        db.commit()
    for _ in range(2):
        assert client.post(f"/api/settings/backups/{backup['id']}/restore", json={"confirmed": True}).status_code == 200
    with Session(engine) as db:
        assert sorted(db.scalars(select(AuditLog.action))) == ["backup", "export", "restore", "restore"]
        assert db.get(AuditLog, live_event_id).actor.email == "later@example.com"


@pytest.mark.parametrize("collision", ["email", "id"])
def test_identity_conflict_rolls_back(transfer_api, collision):
    client, engine, _, staff = transfer_api
    backup = client.post("/api/settings/backups").json()
    with Session(engine) as db:
        db.delete(db.get(User, staff.id))
        db.flush()
        db.add(User(id=staff.id if collision == "id" else 42,
                    email=staff.email if collision == "email" else "replacement@example.com",
                    password_hash="current"))
        db.add(Tool(name="After backup", vendor="local"))
        db.commit()
    response = client.post(f"/api/settings/backups/{backup['id']}/restore", json={"confirmed": True})
    assert response.status_code == 409
    with Session(engine) as db:
        assert db.scalar(select(Tool.name)) == "After backup"
        assert list(db.scalars(select(AuditLog.action))) == ["backup"]


def test_restore_into_empty_database(transfer_api):
    client, engine, _, staff = transfer_api
    backup = client.post("/api/settings/backups").json()
    with Session(engine) as db:
        db.execute(delete(AuditLog))
        db.execute(delete(User))
        db.commit()
    # Fixture supplies an authenticated operator independently of the empty target.
    assert client.post(f"/api/settings/backups/{backup['id']}/restore", json={"confirmed": True}).status_code == 200
    with Session(engine) as db:
        assert db.get(User, staff.id).password_hash == "private-hash"
        assert sorted(db.scalars(select(AuditLog.action))) == ["backup", "restore"]
