from datetime import date, datetime
from typing import Annotated
from urllib.parse import urlparse

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.models import Status


def check_http_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or " " in value:
        raise ValueError("must be a full http:// or https:// link")
    return value


def not_in_future(value: date) -> date:
    if value > date.today():
        raise ValueError("date cannot be in the future")
    return value


# Reusable field types: the basic type is checked first, then our function runs.
Url = Annotated[str, AfterValidator(check_http_url)]
PastDate = Annotated[date, AfterValidator(not_in_future)]


class ApplicationBase(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    company: str = Field(min_length=1, max_length=200)
    role: str = Field(min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=100)
    url: Url | None = None
    source: str | None = Field(default=None, max_length=100)
    applied_on: PastDate | None = None
    deadline: date | None = None
    notes: str | None = None


class ApplicationCreate(ApplicationBase):
    status: Status = Status.saved


class ApplicationUpdate(BaseModel):
    """Every field is optional. Status is not here: it changes only through /status."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    company: str | None = Field(default=None, min_length=1, max_length=200)
    role: str | None = Field(default=None, min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=100)
    url: Url | None = None
    source: str | None = Field(default=None, max_length=100)
    applied_on: PastDate | None = None
    deadline: date | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def required_fields_not_null(self):
        for name in ("company", "role"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class ApplicationRead(ApplicationBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: Status
    created_at: datetime
    updated_at: datetime


class StatusEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_status: Status | None
    to_status: Status
    note: str | None
    changed_at: datetime


class ApplicationDetail(ApplicationRead):
    events: list[StatusEventRead]


class StatusChange(BaseModel):
    to: Status
    note: str | None = Field(default=None, max_length=500)


class ImportRowError(BaseModel):
    row: int
    message: str


class ImportReport(BaseModel):
    created: int
    skipped: int
    errors: list[ImportRowError]


class StatsSummary(BaseModel):
    total: int
    by_status: dict[Status, int]
    response_rate: float | None


class WeeklyCount(BaseModel):
    week_start: date
    applied: int
