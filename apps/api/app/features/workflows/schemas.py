from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.lifecycle_task import LifecycleTaskStatus, TaskPriority
from app.models.request import RequestStatus, RequestType


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Template(Input):
    job_title: str = Field(min_length=1, max_length=120)
    tool_ids: list[int] = Field(min_length=1)


class Start(Input):
    due_date: date | None = None
    assignee_user_id: int | None = None
    priority: TaskPriority = TaskPriority.MEDIUM


class NewTask(Start):
    task_type: Literal["renewal", "handover", "deactivation"]
    account_id: int | None = None
    subscription_id: int | None = None


class TaskUpdate(Start):
    status: LifecycleTaskStatus | None = None
    processing_notes: str | None = Field(None, max_length=2000)
    resolution: Literal["provision", "assign", "skip", "renew", "cancel", "transfer", "verify"] | None = None
    account_id: int | None = None
    device_id: int | None = None
    registered_name: str | None = Field(None, max_length=160)
    identifier: str | None = Field(None, max_length=320)
    recipient_user_id: int | None = None
    external_reference: str | None = Field(None, max_length=240)
    next_renewal_date: date | None = None


class NewRequest(Input):
    account_id: int | None = None
    request_type: RequestType
    description: str = Field(min_length=1, max_length=2000)


class RequestUpdate(Input):
    status: RequestStatus
    processed_by_user_id: int | None = None
    processing_notes: str | None = Field(None, max_length=2000)
