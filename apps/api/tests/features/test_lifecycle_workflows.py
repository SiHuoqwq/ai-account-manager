from datetime import timedelta

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.dependencies import require_user
from app.db.base import shanghai_today
from app.db.session import SessionLocal
from app.models import (Account, AccountAssignment, AssignmentStatus, Device, DeviceAssignment,
                        Renewal, Subscription, Tool, User)


def workflow_client():
    from app.features.workflows.router import router

    app = FastAPI()
    app.include_router(router)
    with SessionLocal() as db:
        admin = User(email="admin@example.com", password_hash="x", role="admin")
        employee = User(email="staff@example.com", password_hash="x", job_title="设计")
        other = User(email="other@example.com", password_hash="x")
        tool = Tool(name="Claude", vendor="Anthropic")
        account = Account(name="共享", identifier="team", tool=tool, owner=employee, is_shared=True)
        device = Device(name="电脑", device_number="01", device_type="laptop", user=employee)
        today = shanghai_today()
        db.add_all([admin, other, AccountAssignment(user=employee, account=account, start_date=today),
                    AccountAssignment(user=other, account=account, start_date=today),
                    DeviceAssignment(account=account, device=device, start_date=today),
                    Subscription(account=account, plan_name="团队", billing_cycle="monthly", amount=20,
                                 currency="USD", start_date=today, next_renewal_date=today)])
        db.commit()
        ids = admin.id, employee.id, other.id, tool.id, account.id
    app.dependency_overrides[require_user] = lambda: admin
    return TestClient(app), ids


def test_offboarding_preserves_snapshot_and_other_members():
    client, (admin, employee, other, tool, account) = workflow_client()
    url = f"/api/workflows/offboarding/{employee}"
    response = client.post(url, json={})
    assert response.status_code == 200, response.text
    tasks = {row["action"]: row for row in response.json()}
    assert set(tasks) == {"revoke", "logout", "handover", "password_change", "deactivation_check", "billing_review"}
    assert client.post(url, json={}).json() == response.json()
    with SessionLocal() as db:
        assert not db.get(User, employee).is_active
    for action, task in tasks.items():
        payload = {"status": "completed", "processing_notes": "已核实"}
        if action == "handover":
            payload["recipient_user_id"] = other
        if action == "password_change":
            payload["external_reference"] = "工单-21"
        if action == "billing_review":
            assert task["snapshot"]["plan_name"] == "团队"
            payload["resolution"] = "cancel"
        done = client.patch(f"/api/workflows/tasks/{task['id']}", json=payload)
        assert done.status_code == 200, done.text
    with SessionLocal() as db:
        assignments = db.scalars(select(AccountAssignment)).all()
        assert [a.user_id for a in assignments if a.status == AssignmentStatus.ACTIVE] == [other]
        assert db.scalar(select(DeviceAssignment)).status == "ended"
        assert db.get(Account, account).owner_user_id == other
        assert db.scalar(select(Subscription)).status == "cancelled"


def test_onboarding_reuses_checklist_after_template_change():
    client, (_, employee, _, tool, _) = workflow_client()
    template = {"job_title": "设计", "tool_ids": [tool]}
    assert client.put("/api/workflows/templates", json=template).status_code == 200
    url = f"/api/workflows/onboarding/{employee}"
    checklist = client.post(url, json={}).json()
    assert checklist[0]["snapshot"]["tool_id"] == tool
    with SessionLocal() as db:
        replacement = Tool(name="其他工具", vendor="测试")
        db.add(replacement)
        db.commit()
        changed = {"job_title": "设计", "tool_ids": [replacement.id]}
    assert client.put("/api/workflows/templates", json=changed).status_code == 200
    assert client.post(url, json={}).json() == checklist
    path = f"/api/workflows/tasks/{checklist[0]['id']}"
    assert client.patch(path, json={"status": "completed", "resolution": "skip"}).status_code == 422
    result = client.patch(path, json={"status": "completed", "resolution": "skip", "processing_notes": "岗位无需"})
    assert result.json()["resolution"] == "skip"


def test_renewal_records_payment_only_once():
    client, ids = workflow_client()
    with SessionLocal() as db:
        subscription = db.scalar(select(Subscription)).id
    row = client.post("/api/workflows/tasks", json={"task_type": "renewal", "subscription_id": subscription}).json()
    path = f"/api/workflows/tasks/{row['id']}"
    payload = {"status": "completed", "resolution": "renew", "next_renewal_date": str(shanghai_today() + timedelta(days=31))}
    assert client.patch(path, json=payload).status_code == 200
    assert client.patch(path, json=payload).status_code == 409
    with SessionLocal() as db:
        assert len(db.scalars(select(Renewal)).all()) == 1


def test_pending_billing_reminder_survives_revocation_until_review():
    from app.models import Notification
    client, (_, employee, _, _, _) = workflow_client()
    tasks = client.post(f"/api/workflows/offboarding/{employee}", json={}).json()
    revoke = next(t for t in tasks if t["action"] == "revoke")
    review = next(t for t in tasks if t["action"] == "billing_review")
    client.patch(f"/api/workflows/tasks/{revoke['id']}", json={"status": "completed", "processing_notes": "已移除"})
    path = f"/api/workflows/tasks/{review['id']}"
    assert client.patch(path, json={"status": "in_progress", "resolution": "verify"}).status_code == 200
    with SessionLocal() as db:
        assert db.scalar(select(Notification).where(Notification.entity_id == review["id"])).status == "unread"
    assert client.patch(path, json={"status": "completed", "resolution": "cancel"}).status_code == 200
    with SessionLocal() as db:
        assert db.scalar(select(Notification).where(Notification.entity_id == review["id"])).status == "handled"


def test_onboarding_assignment_requires_employee_confirmation():
    client, (admin, employee, _, tool, account) = workflow_client()
    client.put("/api/workflows/templates", json={"job_title": "设计", "tool_ids": [tool]})
    row = client.post(f"/api/workflows/onboarding/{employee}", json={}).json()[0]
    result = client.patch(f"/api/workflows/tasks/{row['id']}", json={"status": "completed", "resolution": "assign", "account_id": account})
    assert result.status_code == 200
    confirm = next(t for t in client.get("/api/workflows/tasks").json() if t["action"] == "confirm")
    path = f"/api/workflows/tasks/{confirm['id']}"
    assert client.patch(path, json={"status": "completed"}).status_code == 403
    with SessionLocal() as db:
        person = db.get(User, employee)
    client.app.dependency_overrides[require_user] = lambda: person
    assert [t["id"] for t in client.get("/api/workflows/tasks").json()] == [confirm["id"]]
    assert client.patch(path, json={"status": "completed"}).json()["completed_by_user_id"] == employee



def test_people_update_runs_offboarding_and_preserves_admin_access():
    from app.auth.service import create_session, get_session_user
    from app.features.people.router import router as people_router
    client, (admin, employee, _, _, _) = workflow_client()
    client.app.include_router(people_router)
    with SessionLocal() as db:
        token = create_session(db.get(User, employee))
    path = f"/api/people/{employee}"
    assert client.patch(path, json={"is_active": False}).status_code == 200
    first = client.get("/api/workflows/tasks").json()
    assert len(first) == 6
    assert get_session_user(token) is None
    assert client.put(path, json={"is_active": False}).status_code == 200
    assert client.get("/api/workflows/tasks").json() == first
    assert client.patch(f"/api/people/{admin}", json={"is_active": False, "role": "employee"}).status_code == 422
    assert client.post(f"/api/workflows/offboarding/{admin}", json={}).status_code == 422
    with SessionLocal() as db:
        assert db.get(User, admin).is_active
        assert db.get(User, admin).role == "admin"


def test_bootstrap_login_does_not_reenable_departed_employee(monkeypatch):
    import json
    from app.auth.service import authenticate
    monkeypatch.setenv("AI_MANAGER_BOOTSTRAP_USERS", json.dumps([
        {"email": "boot@example.com", "password": "fixture-password", "role": "employee"}]))
    member = authenticate("boot@example.com", "fixture-password")
    assert member is not None
    client, _ = workflow_client()
    assert client.post(f"/api/workflows/offboarding/{member.id}", json={}).status_code == 200
    assert authenticate("boot@example.com", "fixture-password") is None



def test_concurrent_people_update_and_workflow_share_one_offboarding_snapshot():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from app.features.people.router import router as people_router
    from app.models.lifecycle_task import WorkflowRun

    client, (_, employee, _, _, _) = workflow_client()
    client.app.include_router(people_router)
    ready = Barrier(2)

    def submit(method, url, payload):
        ready.wait(timeout=5)
        return client.request(method, url, json=payload)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(submit, "PATCH", f"/api/people/{employee}", {"is_active": False})
        second = pool.submit(submit, "POST", f"/api/workflows/offboarding/{employee}", {})
        assert first.result().status_code == second.result().status_code == 200
    with SessionLocal() as db:
        assert len(db.scalars(select(WorkflowRun)).all()) == 1
    assert len(client.get("/api/workflows/tasks").json()) == 6
