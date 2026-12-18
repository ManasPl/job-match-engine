from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import Stage


class PostingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    company: str
    title: str
    location: str
    url: str
    skills: list[str]
    min_years: float | None
    salary_lpa: float | None
    remote: bool
    first_seen: datetime


class ManualPosting(BaseModel):
    company: str = Field(min_length=1)
    title: str = Field(min_length=1)
    location: str = ""
    url: str = ""
    description: str = Field(min_length=20)


class MatchOut(BaseModel):
    posting: PostingOut
    score: float
    eligible: bool
    decision: str
    matched_skills: list[str]
    missing_skills: list[str]
    components: dict[str, float]
    reasons: list[str]


class ApplicationIn(BaseModel):
    posting_id: int
    stage: Stage = Stage.saved
    notes: str = ""


class ApplicationPatch(BaseModel):
    stage: Stage | None = None
    notes: str | None = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    posting_id: int
    stage: Stage
    notes: str
    created_at: datetime
    updated_at: datetime
