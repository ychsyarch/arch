from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from typing import Any
from datetime import datetime


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    email: str
    role: str
    is_active: bool


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=12, max_length=128)
    role: str = Field(pattern="^(staff|admin)$")


class UserPatch(BaseModel):
    is_active: bool | None = None
    role: str | None = Field(default=None, pattern="^(staff|admin)$")


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)


class WorkDeleteIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)


class WorkIn(BaseModel):
    work_code: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=255)
    city: str | None = None
    town: str | None = None
    work_type: str | None = None
    completion_year: int | None = None
    area: float | None = None
    floors: int | None = None
    bedrooms: int | None = None
    structure: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    map_url: HttpUrl | None = None
    detail_url: HttpUrl | None = None
    image_url: HttpUrl | None = None
    is_published: bool = False
    public_data: dict[str, Any] = Field(default_factory=dict)
    preferences: dict[str, Any] = Field(default_factory=dict)
    internal_data: dict[str, Any] = Field(default_factory=dict)
    confirmation_status: str | None = None


class WorkPatch(BaseModel):
    title: str | None = None
    city: str | None = None
    town: str | None = None
    work_type: str | None = None
    completion_year: int | None = None
    area: float | None = None
    floors: int | None = None
    bedrooms: int | None = None
    structure: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    map_url: HttpUrl | None = None
    detail_url: HttpUrl | None = None
    image_url: HttpUrl | None = None
    is_published: bool | None = None
    public_data: dict[str, Any] | None = None
    preferences: dict[str, Any] | None = None
    internal_data: dict[str, Any] | None = None
    confirmation_status: str | None = None


class WorkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int | str
    work_code: str
    title: str
    city: str | None
    town: str | None
    work_type: str | None
    completion_year: int | None
    area: float | None
    floors: int | None
    bedrooms: int | None
    structure: str | None
    map_url: str | None
    detail_url: str | None
    image_url: str | None
    cover_url: str | None = None
    is_published: bool
    public_data: dict


class StaffWorkOut(WorkOut):
    preferences: dict
    internal_data: dict
    confirmation_status: str | None = None


class MatchRequest(BaseModel):
    city: str | None = None
    town: str | None = None
    kind: str | None = None
    area_band: int | None = Field(default=None, ge=1, le=3)
    floors: int | None = Field(default=None, ge=0, le=100)
    floors_min: int | None = Field(default=None, ge=0, le=100)
    floors_max: int | None = Field(default=None, ge=0, le=100)
    style: str | None = None
    member: str | None = None
    qualities: list[str] = Field(default_factory=list)
    spaces: list[str] = Field(default_factory=list)


class Recommendation(BaseModel):
    work: WorkOut
    score: int
    reasons: list[str]
    matched_conditions: list[str] = Field(default_factory=list)


class CompareRequest(BaseModel):
    work_ids: list[int] = Field(min_length=2, max_length=4)


class PublicCompareRequest(BaseModel):
    work_ids: list[int | str] = Field(min_length=2, max_length=4)


class ProgressIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    content: str | None = None
    progress_date: str | None = None
    is_public: bool = False


class StaffProgressIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    content: str | None = None
    progress_date: str | None = None


class StaffProgressPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    content: str | None = None
    progress_date: str | None = None


class ProgressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    content: str | None
    progress_date: str | None
    is_public: bool


class WorkReviewDecision(BaseModel):
    status: str = Field(pattern="^(approved|returned)$")
    return_reason: str | None = Field(default=None, max_length=2000)


class WorkReviewOut(BaseModel):
    id: int
    work_id: int
    work_code: str
    title: str
    submitted_by_id: int | None
    submitted_by: str
    reviewed_by_id: int | None
    status: str
    return_reason: str | None
    created_at: datetime
    updated_at: datetime
