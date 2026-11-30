from dataclasses import dataclass
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from pydantic import BaseModel, EmailStr, Field
from datetime import date
from sqlalchemy import select

from app.features.accounts.schemas import (
    AccountCreate, AssignmentCreate, DeviceAssignmentCreate, DeviceCreate, SubscriptionCreate, ToolCreate,
)
from app.models import Account, AccountAssignment, Device, DeviceAssignment, Subscription, Tool, User


class EmployeeFields(BaseModel):
    email: EmailStr
    name: str | None = Field(None, max_length=120)
    department: str | None = Field(None, max_length=120)
    job_title: str | None = Field(None, max_length=120)
    joined_on: date | None = None
    left_on: date | None = None


@dataclass(frozen=True)
class Sheet:
    title: str
    model: type
    schema: type[BaseModel]
    keys: tuple[str, ...]
    fields: dict[str, str]

    def attr(self, field):
        return {"registered_name": "name", "shared": "is_shared"}.get(field, field)


binding = {"account_id": "账号编号", "status": "状态", "start_date": "开始日期",
           "end_date": "结束日期", "notes": "备注"}
SHEETS = [
    Sheet("工具", Tool, ToolCreate, ("name",), {
        "name": "名称", "vendor": "厂商", "website_url": "官网", "login_url": "登录网址"}),
    Sheet("员工", User, EmployeeFields, ("email",), {
        "email": "邮箱", "name": "姓名", "department": "部门", "job_title": "职位",
        "joined_on": "入职日期", "left_on": "离职日期"}),
    Sheet("账号", Account, AccountCreate, ("tool_id", "identifier"), {
        "tool_id": "工具编号", "registered_name": "注册名称", "identifier": "账号标识",
        "status": "状态", "owner_user_id": "负责人编号", "shared": "共享账号", "notes": "备注"}),
    Sheet("套餐", Subscription, SubscriptionCreate, ("account_id", "plan_name", "start_date"), {
        "account_id": "账号编号", "plan_name": "套餐名称", "billing_cycle": "计费周期",
        "amount": "金额", "currency": "币种", "exchange_rate": "汇率", "exchange_rate_date": "汇率日期",
        "start_date": "开始日期", "next_renewal_date": "下次续费日期", "payment_notes": "付款备注", "status": "状态"}),
    Sheet("设备", Device, DeviceCreate, ("device_number",), {
        "name": "名称", "device_number": "设备编号", "device_type": "设备类型", "user_id": "员工编号",
        "department": "部门", "status": "状态", "notes": "备注"}),
    Sheet("员工绑定", AccountAssignment, AssignmentCreate, ("account_id", "user_id", "start_date"), {
        **binding, "user_id": "员工编号", "relation_type": "关系类型"}),
    Sheet("设备绑定", DeviceAssignment, DeviceAssignmentCreate, ("account_id", "device_id", "start_date"), {
        **binding, "device_id": "设备编号"}),
]


def workbook(db=None, scope=None):
    book = Workbook(write_only=True)
    for sheet in SHEETS:
        if scope and sheet.title != scope:
            continue
        page = book.create_sheet(sheet.title)
        page.freeze_panes = "B2"
        page.append(["编号", *sheet.fields.values()])
        if db is None:
            continue
        for record in db.scalars(select(sheet.model).order_by(sheet.model.id)):
            values = [getattr(record, sheet.attr(key)) for key in sheet.fields]
            cells = []
            for value in (record.id, *values):
                cell = WriteOnlyCell(page, value=str(value) if isinstance(value, Decimal) else value)
                if isinstance(cell.value, str):
                    cell.data_type = "s"
                cells.append(cell)
            page.append(cells)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()
