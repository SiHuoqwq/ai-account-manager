from sqlalchemy import select

from app.auth.dependencies import require_user
from app.db.session import SessionLocal
from app.models import AuditLog, User
from test_lifecycle_workflows import workflow_client


def test_request_scope_assignment_completion_and_audit():
    client, (admin, employee, other, _, account) = workflow_client()

    def login(user_id):
        with SessionLocal() as db:
            user = db.get(User, user_id)
        client.app.dependency_overrides[require_user] = lambda: user

    login(employee)
    url = "/api/workflows/requests"
    payload = {"request_type": "problem", "account_id": account, "description": "无法登录"}
    assert client.post(url, json={**payload, "account_id": 999}).status_code == 404
    result = client.post(url, json=payload)
    assert result.status_code == 201
    path = f"{url}/{result.json()['id']}"
    assert client.patch(path, json={"status": "completed"}).status_code == 403
    login(other)
    assert client.get(url).json() == []
    login(admin)
    assigned = client.patch(path, json={"status": "in_progress", "processed_by_user_id": admin})
    assert assigned.json()["processed_by_user_id"] == admin
    assert client.patch(path, json={"status": "completed", "processing_notes": "已恢复"}).status_code == 200
    login(employee)
    assert client.get(url).json()[0]["completed_at"]
    with SessionLocal() as db:
        assert len(db.scalars(select(AuditLog).where(AuditLog.entity_type == "account_request")).all()) == 3
