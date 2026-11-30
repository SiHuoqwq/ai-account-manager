from datetime import timedelta
from io import BytesIO

from openpyxl import Workbook, load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.workflows.schemas import Start
from app.features.workflows.service import start_run
from app.models import Tool, User
from transfer_fixtures import transfer_api


def preview(client, sheets):
    wb = Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        sheet = wb.create_sheet(title)
        for row in rows:
            sheet.append(row)
    buffer = BytesIO()
    wb.save(buffer)
    result = client.post("/api/settings/import/preview", content=buffer.getvalue())
    assert result.status_code == 200, result.text
    return result.json()


def confirm(client, report, confirmed=True):
    return client.post("/api/settings/import/confirm", json={
        "token": report["token"], "confirmed": confirmed,
    })


def test_import_export(transfer_api):
    client, engine, _, _ = transfer_api
    data = {
        "工具": [["编号", "名称", "厂商"], [40, "Chat", "Example"]],
        "员工": [["编号", "邮箱"], [50, "reader@example.com"]],
        "账号": [["编号", "工具编号", "注册名称", "账号标识"], [60, 40, "工作账号", "work"]],
        "套餐": [["账号编号", "套餐名称", "计费周期", "金额", "开始日期", "下次续费日期"],
               [60, "标准", "monthly", "15.30", "2026-01-01", "2026-02-01"]],
        "设备": [["编号", "名称", "设备编号", "设备类型"], [70, "办公本", "PC1", "laptop"]],
        "员工绑定": [["账号编号", "员工编号", "开始日期"], [60, 50, "2026-01-01"]],
        "设备绑定": [["账号编号", "设备编号", "开始日期"], [60, 70, "2026-01-01"]],
    }
    report = preview(client, data)
    assert report["errors"] == []
    with Session(engine) as db:
        assert db.get(Tool, 40) is None
    assert confirm(client, report, False).status_code == 422
    assert confirm(client, report).status_code == 200
    duplicate = preview(client, data)
    assert all(row["action"] == "unchanged" for row in duplicate["rows"])
    data["工具"][1][2] = "新厂商"
    update = preview(client, data)
    assert update["rows"][0]["before"]["厂商"] == "Example"
    assert update["rows"][0]["after"]["厂商"] == "新厂商"
    with Session(engine) as db:
        db.get(Tool, 40).vendor = "其他修改"
        db.commit()
    assert confirm(client, update).status_code == 409
    export = client.get("/api/settings/export")
    assert export.status_code == 200
    wb = load_workbook(BytesIO(export.content))
    assert set(wb.sheetnames) == set(data)
    assert "private-hash" not in str(list(wb["员工"].values))
    assert wb["工具"]["C2"].value == "其他修改"
    template = load_workbook(BytesIO(client.get("/api/settings/template").content))
    for title in wb.sheetnames:
        assert list(template[title].values) == [next(wb[title].values)]
    roundtrip = client.post("/api/settings/import/preview", content=export.content).json()
    assert roundtrip["errors"] == []
    assert all(row["action"] == "unchanged" for row in roundtrip["rows"])
    fresh = preview(client, data)
    assert confirm(client, fresh).json() == {"count": 1}
    backup = client.post("/api/settings/backups").json()
    with Session(engine) as db:
        db.get(Tool, 40).vendor = "待还原"
        db.commit()
    assert client.post(f"/api/settings/backups/{backup['id']}/restore", json={"confirmed": True}).is_success
    restored = preview(client, data)
    assert restored["errors"] == []
    assert all(row["action"] == "unchanged" for row in restored["rows"])
    assert client.get("/api/settings/audits", params={"entity": "excel"}).json()[0]["action"] == "export"


def test_import_requires_offboarding_workflow(transfer_api):
    client, engine, current, staff = transfer_api
    headers = ["邮箱", "离职日期"]
    report = preview(client, {"员工": [
        headers, [staff.email, "2026-11-01"], ["new@example.com", "2026-11-01"],
    ]})
    assert [error["row"] for error in report["errors"]] == [2, 3]
    assert all("任务中心" in error["message"] for error in report["errors"])
    assert report["token"] is None
    with Session(engine) as db:
        assert db.get(User, staff.id).left_on is None
        assert db.scalar(select(User).where(User.email == "new@example.com")) is None
        start_run(db, current[0], staff.id, "offboarding", Start())
        db.commit()
        departure = db.get(User, staff.id).left_on

    changed = preview(client, {"员工": [headers, [staff.email, departure - timedelta(days=1)]]})
    assert changed["token"] is None
    assert "任务中心" in changed["errors"][0]["message"]

    exported = client.get("/api/settings/export", params={"scope": "员工"})
    assert exported.is_success
    report = client.post("/api/settings/import/preview", content=exported.content).json()
    assert report["errors"] == []
    departed = next(row for row in report["rows"] if row["id"] == staff.id)
    assert departed["after"]["离职日期"] == departure.isoformat()
    assert departed["action"] == "unchanged"
    assert confirm(client, report).json() == {"count": 0}
    with Session(engine) as db:
        assert db.get(User, staff.id).is_active is False
        assert db.get(User, staff.id).left_on == departure


def test_invalid_batch(transfer_api):
    client, engine, _, _ = transfer_api
    report = preview(client, {
        "工具": [["名称", "厂商"], ["Valid", "Vendor"]],
        "账号": [["工具编号", "注册名称", "账号标识"], [9999, "工作账号", "work"]],
        "员工": [["邮箱", "password_hash"], ["admin@example.com", "bad"]],
    })
    assert {e["sheet"] for e in report["errors"]} == {"账号", "员工"}
    assert report["token"] is None
    with Session(engine) as db:
        assert db.scalar(select(Tool)) is None
