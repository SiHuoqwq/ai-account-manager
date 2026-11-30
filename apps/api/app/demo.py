"""Populate a fresh demonstration database with fictional subscriptions and people."""

import os
import secrets
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select

from app.auth.service import hash_password
from app.db.base import shanghai_today, shanghai_now
from app.db.session import SessionLocal
from app.models import Account, AccountAssignment, Device, DeviceAssignment, Renewal, Subscription, Tool, User


def main() -> None:
    today = shanghai_today()
    start = today - timedelta(days=75)
    password = os.environ.get("AI_MANAGER_DEMO_PASSWORD") or secrets.token_urlsafe(15)
    with SessionLocal.begin() as db:
        if db.scalar(select(User.id).limit(1)) or db.scalar(select(Tool.id).limit(1)):
            raise SystemExit("演示初始化只适用于空库，请另选一个数据库文件。")
        staff = []
        for name, alias, department, position in [
            ("陈予安", "admin", "运营部", "账号管理员"), ("林澄", "lin", "研发部", "工程师"),
            ("许知夏", "xu", "设计部", "设计师"), ("周景", "zhou", "研发部", "工程师"),
        ]:
            person = User(name=name, email=f"{alias}@example.com", department=department,
                          job_title=position, joined_on=start, role="admin" if alias == "admin" else "employee",
                          password_hash=hash_password(password))
            db.add(person)
            staff.append(person)
        tools = [Tool(name=n, vendor=v) for n, v in [
            ("ChatGPT", "OpenAI"), ("Claude", "Anthropic"), ("Codex", "OpenAI"), ("Gemini", "Google")]]
        db.add_all(tools)
        db.flush()
        devices = []
        for i, person in enumerate(staff[1:], start=1):
            device = Device(name=f"{person.name}的工作站", device_number=f"WS-{100+i}",
                            device_type="laptop", user_id=person.id, department=person.department)
            db.add(device)
            devices.append(device)
        db.flush()
        for tool_index, alias, plan, cycle, amount, currency, rate, users, days in [
            (0, "studio", "团队席位", "annual", "2400", "CNY", "1", [1, 2], 14),
            (1, "engineering", "研发订阅", "monthly", "20", "USD", "7.1", [1, 3], 3),
            (2, "development", "开发订阅", "monthly", "168", "CNY", "1", [3], 24),
            (3, "design", "设计订阅", "quarterly", "60", "EUR", "7.7", [2], 30),
            (1, "reserve", "研发订阅", "monthly", "20", "USD", "7.1", [], 9),
        ]:
            owner = staff[users[0]] if users else None
            account = Account(tool=tools[tool_index], name=owner.name if len(users)==1 else "栖原工作室",
                              identifier=f"{alias}@example.com", is_shared=len(users)>1,
                              opened_by=staff[0], owner=owner)
            db.add(account)
            db.flush()
            for i in users:
                db.add(AccountAssignment(account=account, user=staff[i], start_date=start))
                db.add(DeviceAssignment(account=account, device=devices[i-1], start_date=start,
                                        last_confirmed_at=shanghai_now()))
            subscription = Subscription(account=account, plan_name=plan, billing_cycle=cycle,
                currency=currency, amount=Decimal(amount), exchange_rate=Decimal(rate),
                exchange_rate_date=today, start_date=start, next_renewal_date=today+timedelta(days=days))
            db.add(subscription)
            db.flush()
            db.add(Renewal(account=account, subscription=subscription, renewed_at=shanghai_now(),
                amount=subscription.amount, currency=currency, next_renewal_date=subscription.next_renewal_date,
                exchange_rate=subscription.exchange_rate, exchange_rate_date=today,
                created_by=staff[0], notes="虚构演示账单"))
    print("演示管理员 admin@example.com，员工 lin@example.com")
    if "AI_MANAGER_DEMO_PASSWORD" not in os.environ:
        print("本次生成的演示密码", password)


if __name__ == "__main__":
    main()

