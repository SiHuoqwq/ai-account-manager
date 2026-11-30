from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models.account import AccountStatus
from app.models.assignment import AssignmentStatus
from app.models.device import DeviceStatus, DeviceType
from app.models.subscription import BillingCycle, SubscriptionStatus
from app.models.user import UserRole


class ToolCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    vendor: str = Field(min_length=1, max_length=120)
    website_url: str | None = Field(default=None, max_length=500)
    login_url: str | None = Field(default=None, max_length=500)


class ToolUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    vendor: str | None = Field(default=None, min_length=1, max_length=120)
    website_url: str | None = Field(default=None, max_length=500)
    login_url: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None


class ToolResponse(ToolCreate):
    id: int
    is_active: bool
    archived_at: datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class PersonCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    name: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    job_title: str | None = Field(default=None, max_length=120)
    role: UserRole = UserRole.EMPLOYEE
    joined_on: date | None = None


class PersonUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    job_title: str | None = Field(default=None, max_length=120)
    role: UserRole | None = None
    is_active: bool | None = None
    joined_on: date | None = None
    left_on: date | None = None


class PersonResponse(BaseModel):
    id: int
    email: EmailStr
    name: str | None = None
    department: str | None = None
    job_title: str | None = None
    role: UserRole
    is_active: bool
    joined_on: date | None = None
    left_on: date | None = None
    model_config = ConfigDict(from_attributes=True)


class AccountCreate(BaseModel):
    tool_id: int = Field(gt=0)
    registered_name: str = Field(min_length=1, max_length=160)
    identifier: str = Field(min_length=1, max_length=320)
    status: AccountStatus = AccountStatus.ACTIVE
    owner_user_id: int | None = Field(default=None, gt=0)
    notes: str | None = None
    shared: bool = False

    @model_validator(mode="after")
    def shared_accounts_require_owner(self) -> "AccountCreate":
        if self.shared and self.owner_user_id is None:
            raise ValueError("Shared accounts require a responsible owner")
        return self


class AccountUpdate(BaseModel):
    tool_id: int | None = Field(default=None, gt=0)
    registered_name: str | None = Field(default=None, min_length=1, max_length=160)
    identifier: str | None = Field(default=None, min_length=1, max_length=320)
    status: AccountStatus | None = None
    owner_user_id: int | None = Field(default=None, gt=0)
    notes: str | None = None
    shared: bool | None = None


class AccountResponse(BaseModel):
    id: int
    tool_id: int
    tool_name: str
    registered_name: str
    name: str
    identifier: str
    status: AccountStatus
    shared: bool
    opened_by_user_id: int | None
    owner_user_id: int | None
    active_user_ids: list[int]
    active_device_ids: list[int]
    notes: str | None
    archived_at: datetime | None


class AssignmentCreate(BaseModel):
    account_id: int = Field(gt=0)
    user_id: int = Field(gt=0)
    relation_type: str = Field(default="user", min_length=1, max_length=40)
    status: AssignmentStatus = AssignmentStatus.ACTIVE
    start_date: date
    end_date: date | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def dates_are_ordered(self) -> "AssignmentCreate":
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class AssignmentEnd(BaseModel):
    end_date: date
    notes: str | None = None


class AssignmentResponse(BaseModel):
    id: int
    account_id: int
    user_id: int
    relation_type: str
    status: AssignmentStatus
    start_date: date
    end_date: date | None
    notes: str | None


class DeviceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    device_number: str = Field(min_length=1, max_length=120)
    device_type: DeviceType
    user_id: int | None = Field(default=None, gt=0)
    department: str | None = Field(default=None, max_length=120)
    status: DeviceStatus = DeviceStatus.ACTIVE
    notes: str | None = None


class DeviceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    device_type: DeviceType | None = None
    user_id: int | None = Field(default=None, gt=0)
    department: str | None = Field(default=None, max_length=120)
    status: DeviceStatus | None = None
    notes: str | None = None


class DeviceResponse(DeviceCreate):
    id: int
    archived_at: datetime | None = None
    model_config = ConfigDict(from_attributes=True)


class DeviceAssignmentCreate(BaseModel):
    account_id: int = Field(gt=0)
    device_id: int = Field(gt=0)
    status: AssignmentStatus = AssignmentStatus.ACTIVE
    start_date: date
    end_date: date | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def dates_are_ordered(self) -> "DeviceAssignmentCreate":
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class DeviceAssignmentResponse(BaseModel):
    id: int
    account_id: int
    device_id: int
    status: AssignmentStatus
    start_date: date
    end_date: date | None
    notes: str | None


class SubscriptionCreate(BaseModel):
    account_id: int = Field(gt=0)
    plan_name: str = Field(min_length=1, max_length=160)
    billing_cycle: BillingCycle
    amount: Decimal = Field(ge=0, decimal_places=2)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0)
    exchange_rate_date: date | None = None
    start_date: date
    next_renewal_date: date
    payment_notes: str | None = None
    status: SubscriptionStatus = SubscriptionStatus.ACTIVE

    @model_validator(mode="after")
    def renewal_date_is_valid(self) -> "SubscriptionCreate":
        if self.next_renewal_date < self.start_date:
            raise ValueError("next_renewal_date must be on or after start_date")
        return self


class SubscriptionUpdate(BaseModel):
    plan_name: str | None = Field(default=None, min_length=1, max_length=160)
    billing_cycle: BillingCycle | None = None
    amount: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0)
    exchange_rate_date: date | None = None
    start_date: date | None = None
    next_renewal_date: date | None = None
    payment_notes: str | None = None
    status: SubscriptionStatus | None = None


class SubscriptionResponse(BaseModel):
    id: int
    account_id: int
    plan_name: str
    billing_cycle: BillingCycle
    amount: Decimal
    currency: str
    exchange_rate: Decimal | None
    exchange_rate_date: date | None
    start_date: date
    next_renewal_date: date
    payment_notes: str | None
    status: SubscriptionStatus
    archived_at: datetime | None


class RenewalCreate(BaseModel):
    renewed_at: datetime
    amount: Decimal = Field(ge=0, decimal_places=2)
    currency: str = Field(min_length=3, max_length=3)
    exchange_rate: Decimal | None = Field(default=None, gt=0)
    exchange_rate_date: date | None = None
    next_renewal_date: date
    notes: str | None = None


class RenewalResponse(BaseModel):
    id: int
    account_id: int
    subscription_id: int
    renewed_at: datetime
    amount: Decimal
    currency: str
    exchange_rate: Decimal | None = None
    exchange_rate_date: date | None = None
    next_renewal_date: date
    notes: str | None
    created_by_user_id: int | None
