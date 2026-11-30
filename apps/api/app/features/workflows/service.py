from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.base import shanghai_now, shanghai_today
from app.features.accounts.service import _audit
from app.models import (Account, AccountAssignment, AccountStatus, AssignmentStatus, Device,
                        DeviceAssignment, LifecycleTask, Notification, Renewal, Session as LoginSession,
                        Subscription, Tool, User)
from app.models.assignment import active_account_assignments
from app.models.lifecycle_task import OnboardingTemplate, WorkflowRun
from app.models.subscription import SubscriptionStatus

from .schemas import NewTask, Start, TaskUpdate


def record(db, model, key):
    # SQLite ignores FOR UPDATE. Reserve the write transaction before reading the checklist.
    connection = db.connection()
    if connection.dialect.name == "sqlite" and not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
    row = db.get(model, key, with_for_update=True) if key is not None else None
    if row is None:
        raise HTTPException(404, "指定的记录不存在")
    return row


def check(condition, message):
    if not condition:
        raise HTTPException(422, message)


def active_user(db, key):
    user = record(db, User, key)
    check(user.is_active, "请选择在职人员")
    return user


def live_account(db, key):
    account = record(db, Account, key)
    check(account.status == AccountStatus.ACTIVE and not account.archived_at, "账号已停用")
    return account


def add_task(db, actor, options, kind, action, snapshot, *, person=None, account=None, run=None):
    assignee = options.assignee_user_id or actor.id
    active_user(db, assignee)
    task = LifecycleTask(task_type=kind, action=action, snapshot=snapshot, user_id=person,
                         account_id=account, run_id=run, assignee_user_id=assignee,
                         priority=options.priority, due_date=options.due_date or shanghai_today() + timedelta(days=7))
    db.add(task)
    db.flush()
    _audit(db, actor, "create", "lifecycle_task", task.id, after={"action": action, "assignee_user_id": assignee})
    if action == "billing_review":
        db.add(Notification(notification_type="offboarding_billing_review", target_user_id=actor.id,
                            entity_type="lifecycle_task", entity_id=task.id, triggered_at=shanghai_now(),
                            trigger_date=shanghai_today()))
    return task


def subscription_snapshot(subscription):
    return {"subscription_id": subscription.id, "plan_name": subscription.plan_name,
            "amount": str(subscription.amount), "currency": subscription.currency,
            "exchange_rate": str(subscription.exchange_rate) if subscription.exchange_rate is not None else None,
            "exchange_rate_date": subscription.exchange_rate_date.isoformat() if subscription.exchange_rate_date else None,
            "billing_cycle": subscription.billing_cycle.value, "next_renewal_date": str(subscription.next_renewal_date)}


def offboard(db, actor, person, run, options):
    check(options.assignee_user_id != person.id, "离职任务须由其他在职人员负责")
    now = shanghai_now()
    person.is_active = False
    person.left_on = person.left_on or now.date()
    db.execute(update(LoginSession).where(LoginSession.user_id == person.id, LoginSession.revoked_at.is_(None))
               .values(revoked_at=now))
    _audit(db, actor, "state_change", "user", person.id, after={"is_active": False, "run_id": run.id})

    def task(kind, action, account, **details):
        add_task(db, actor, options, kind, action, {"account_name": account.name, "identifier": account.identifier, **details},
                 person=person.id, account=account.id, run=run.id)

    accounts = {a.id: a for a in person.owned_accounts if a.status == AccountStatus.ACTIVE}
    for assignment in active_account_assignments(db, person.id):
        accounts[assignment.account_id] = assignment.account
        task("offboarding", "revoke", assignment.account, assignment_id=assignment.id)
    for device in person.devices:
        for assignment in device.assignments:
            if assignment.is_active:
                accounts[assignment.account_id] = assignment.account
                task("offboarding", "logout", assignment.account, device_assignment_id=assignment.id,
                     device_name=device.name, device_id=device.id)
    for account in accounts.values():
        task("deactivation", "deactivation_check", account)
        if account.is_shared or account.owner_user_id == person.id:
            task("handover", "handover", account, owner_user_id=account.owner_user_id)
        if account.is_shared:
            task("password_change", "password_change", account)
        for subscription in account.subscriptions:
            if subscription.status == SubscriptionStatus.ACTIVE and not subscription.archived_at:
                task("renewal", "billing_review", account, **subscription_snapshot(subscription))


def start_run(db: Session, actor: User, user_id: int, kind: str, options: Start):
    person = record(db, User, user_id)
    if kind == "offboarding":
        check(person.id != actor.id, "不能停用自己的账号")
    check(person.role == "employee", "请选择员工")
    last = db.scalar(select(WorkflowRun).where(WorkflowRun.user_id == user_id).order_by(WorkflowRun.id.desc()).limit(1))
    if last and last.kind == kind and not (kind == "offboarding" and person.is_active):
        run = last
    else:
        run = WorkflowRun(kind=kind, user_id=user_id, created_at=shanghai_now())
        db.add(run)
        db.flush()
        if kind == "offboarding":
            offboard(db, actor, person, run, options)
        else:
            check(person.is_active, "请选择在职员工")
            template = db.get(OnboardingTemplate, person.job_title) if person.job_title else None
            check(template, "请先为员工岗位设置入职模板")
            for tool_id in template.tool_ids:
                tool = record(db, Tool, tool_id)
                add_task(db, actor, options, "onboarding", "onboard", {"tool_id": tool.id, "tool_name": tool.name},
                         person=user_id, run=run.id)
    return list(db.scalars(select(LifecycleTask).where(LifecycleTask.run_id == run.id).order_by(LifecycleTask.id)))


def create_task(db, actor, data: NewTask):
    if data.task_type == "renewal":
        subscription = record(db, Subscription, data.subscription_id)
        check(subscription.status == SubscriptionStatus.ACTIVE and not subscription.archived_at, "订阅已停用")
        check(data.account_id in (None, subscription.account_id), "订阅与账号不匹配")
        return add_task(db, actor, data, "renewal", "renewal", subscription_snapshot(subscription),
                        account=subscription.account_id)
    account = live_account(db, data.account_id)
    return add_task(db, actor, data, data.task_type, data.task_type, {"account_name": account.name}, account=account.id)


def onboard(db, task, data, actor):
    active_user(db, task.user_id)
    check(data.resolution in ("provision", "assign", "skip"), "请选择入职处理方式")
    if data.resolution == "skip":
        check(data.processing_notes, "请说明跳过原因")
        return
    tool_id = task.snapshot["tool_id"]
    if data.resolution == "provision":
        check(data.registered_name and data.identifier, "请填写开户名义和账号标识")
        account = Account(tool_id=tool_id, name=data.registered_name, identifier=data.identifier,
                          opened_by_user_id=actor.id, owner_user_id=task.user_id)
        db.add(account)
        db.flush()
        _audit(db, actor, "create", "account", account.id, after={"tool_id": tool_id})
    else:
        account = live_account(db, data.account_id)
        check(account.tool_id == tool_id, "账号与模板工具不匹配")
    task.account_id = account.id
    if not any(a.user_id == task.user_id and a.is_active for a in account.assignments):
        if any(a.is_active for a in account.assignments):
            check(account.owner_user_id, "共享账号必须有负责人")
            account.is_shared = True
        db.add(AccountAssignment(account_id=account.id, user_id=task.user_id, start_date=shanghai_today()))
        _audit(db, actor, "bind", "account", account.id, after={"user_id": task.user_id, "task_id": task.id})
    if data.device_id:
        device = record(db, Device, data.device_id)
        check(device.user_id == task.user_id and device.status == "active", "请选择该员工的在用设备")
        if not any(a.account_id == account.id and a.is_active for a in device.assignments):
            db.add(DeviceAssignment(account_id=account.id, device_id=device.id, start_date=shanghai_today()))
            _audit(db, actor, "bind", "device", device.id, after={"account_id": account.id, "task_id": task.id})
    add_task(db, actor, Start(assignee_user_id=task.user_id, due_date=task.due_date), "onboarding", "confirm",
             {"account_name": account.name}, person=task.user_id, account=account.id, run=task.run_id)


def handover(db, task, data, actor):
    recipient = active_user(db, data.recipient_user_id)
    check(recipient.id != task.user_id, "接收人不能是离职员工")
    account = live_account(db, task.account_id)
    before = account.owner_user_id
    account.owner_user_id = recipient.id
    task.recipient_user_id = recipient.id
    _audit(db, actor, "handover", "account", account.id, before={"owner_user_id": before},
           after={"owner_user_id": recipient.id, "task_id": task.id})


def billing(db, task, data, actor):
    subscription = record(db, Subscription, (task.snapshot or {}).get("subscription_id"))
    if data.resolution == "cancel":
        subscription.status = SubscriptionStatus.CANCELLED
    elif data.resolution == "transfer":
        check(subscription.status == SubscriptionStatus.ACTIVE, "订阅已停用")
        handover(db, task, data, actor)
    elif data.resolution == "renew" and task.action == "renewal":
        check(subscription.status == SubscriptionStatus.ACTIVE, "订阅已停用")
        check(data.next_renewal_date and data.next_renewal_date > max(shanghai_today(), subscription.next_renewal_date),
              "下次续费日必须晚于本期续费日和今天")
        check(str(subscription.next_renewal_date) == task.snapshot["next_renewal_date"], "该期续费已处理")
        renewal = Renewal(account_id=task.account_id, subscription_id=subscription.id, renewed_at=shanghai_now(),
                          amount=subscription.amount, currency=subscription.currency, next_renewal_date=data.next_renewal_date,
                          created_by_user_id=actor.id, notes=data.processing_notes,
                          exchange_rate=subscription.exchange_rate, exchange_rate_date=subscription.exchange_rate_date)
        db.add(renewal)
        db.flush()
        _audit(db, actor, "create", "renewal", renewal.id, after={"subscription_id": subscription.id})
        subscription.next_renewal_date = data.next_renewal_date
    else:
        raise HTTPException(422, "请选择有效的订阅处理结果")
    _audit(db, actor, "update", "subscription", subscription.id, after={"resolution": data.resolution,
           "next_renewal_date": str(subscription.next_renewal_date)})


def complete(db, task, data, actor):
    action = task.action or task.task_type
    if action == "onboard":
        onboard(db, task, data, actor)
    elif action in ("revoke", "logout"):
        check(data.processing_notes, "请记录处理结果")
        model, key = (AccountAssignment, "assignment_id") if action == "revoke" else (DeviceAssignment, "device_assignment_id")
        assignment = record(db, model, task.snapshot[key])
        if assignment.status == AssignmentStatus.ACTIVE:
            assignment.status = AssignmentStatus.ENDED
            assignment.end_date = shanghai_today()
            _audit(db, actor, "unbind", model.__tablename__, assignment.id, after={"task_id": task.id})
    elif action == "handover":
        handover(db, task, data, actor)
    elif action == "password_change":
        check(data.external_reference and data.processing_notes, "请记录外部改密工单引用及结果")
        task.external_reference = data.external_reference
    elif action in ("renewal", "billing_review"):
        billing(db, task, data, actor)
        db.execute(update(Notification).where(Notification.entity_type == "lifecycle_task", Notification.entity_id == task.id)
                   .values(status="handled", handled_at=shanghai_now()))
    elif action == "deactivation":
        account = live_account(db, task.account_id)
        check(not any(a.is_active for a in account.assignments), "请先回收有效使用关系")
        account.status = AccountStatus.INACTIVE
        _audit(db, actor, "state_change", "account", account.id, after={"status": "inactive"})
    elif action == "deactivation_check":
        check(data.processing_notes, "请记录停用检查结果")
    task.completed_at = shanghai_now()
    task.completed_by_user_id = actor.id


def change_task(db, actor, task_id, data: TaskUpdate):
    task = record(db, LifecycleTask, task_id)
    if actor.role != "admin":
        if not (task.action == "confirm" and task.user_id == actor.id and data.status == "completed"
                and data.model_fields_set <= {"status", "processing_notes"}):
            raise HTTPException(403, "仅可确认自己的入职账号")
    if task.action == "confirm" and data.status == "completed" and actor.id != task.user_id:
        raise HTTPException(403, "请由员工本人确认")
    previous = task.status.value
    if previous == "archived" or (previous == "completed" and data.status != "archived"):
        raise HTTPException(409, "任务已结束")
    if data.status == "archived":
        check(previous == "completed" and data.model_fields_set == {"status"}, "归档时请保留原处理记录")
        task.archived_at = shanghai_now()
    elif data.status == "completed":
        complete(db, task, data, actor)
    else:
        check(data.status in (None, "in_progress"), "无效的状态变更")
        check(data.resolution is None or (data.resolution == "verify" and task.action in ("renewal", "billing_review")
              and data.status == "in_progress"), "请完成任务或标记为待核实")
    if data.assignee_user_id is not None:
        active_user(db, data.assignee_user_id)
        task.assignee_user_id = data.assignee_user_id
    for key in ("due_date", "priority", "processing_notes", "resolution", "status"):
        value = getattr(data, key)
        if key in data.model_fields_set and value is not None:
            setattr(task, key, value)
    _audit(db, actor, "update", "lifecycle_task", task.id, before={"status": previous},
           after={"status": task.status, "assignee_user_id": task.assignee_user_id, "resolution": task.resolution,
                  "recipient_user_id": task.recipient_user_id})
    return task
