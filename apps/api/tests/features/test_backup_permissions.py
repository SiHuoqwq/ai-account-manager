from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Tool, User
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
