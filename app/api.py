import hashlib
from collections.abc import Iterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.collectors.base import RawPosting
from app.db import SessionLocal, init_db
from app.models import Application, Posting, Stage, StageEvent, utcnow
from app.pipeline.ingest import upsert
from app.pipeline.normalize import dedupe_key
from app.profile import Profile
from app.schemas import (
    ApplicationIn,
    ApplicationOut,
    ApplicationPatch,
    ManualPosting,
    MatchOut,
    PostingOut,
)
from app.service import rank_postings


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Job Match Engine", version="0.1.0", lifespan=lifespan)

# Allowed stage moves. Rejected is reachable from anywhere; nothing leaves offer/rejected
# except a correction back to the previous stage, which is handled by recording it as an event.
TRANSITIONS = {
    Stage.saved: {Stage.applied, Stage.rejected},
    Stage.applied: {Stage.interview, Stage.rejected, Stage.offer},
    Stage.interview: {Stage.offer, Stage.rejected},
    Stage.offer: set(),
    Stage.rejected: set(),
}


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_profile() -> Profile:
    return Profile.load()


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/postings", response_model=list[PostingOut])
def list_postings(company: str | None = None, limit: int = 100, db: Session = Depends(get_db)):
    q = select(Posting).order_by(Posting.first_seen.desc()).limit(min(limit, 500))
    if company:
        q = q.where(func.lower(Posting.company) == company.lower())
    return db.scalars(q).all()


@app.post("/postings", response_model=PostingOut, status_code=201)
def add_manual_posting(body: ManualPosting, db: Session = Depends(get_db)):
    """For postings found anywhere else: paste the text in."""
    ext = hashlib.sha256((body.company + body.title + body.description).encode()).hexdigest()[:16]
    raw = RawPosting("manual", ext, body.company, body.title, body.location, body.url, body.description)
    upsert(db, [raw])
    key = dedupe_key(body.company, body.title, body.location)
    return db.scalar(select(Posting).where(Posting.dedupe_key == key))


@app.get("/matches", response_model=list[MatchOut])
def matches(
    limit: int = 25,
    include_ineligible: bool = False,
    db: Session = Depends(get_db),
    profile: Profile = Depends(get_profile),
):
    out = []
    for p, m in rank_postings(db, profile, limit=limit, eligible_only=not include_ineligible):
        d = m.to_dict()
        d.pop("posting_id")
        out.append(MatchOut(posting=PostingOut.model_validate(p), **d))
    return out


@app.post("/applications", response_model=ApplicationOut, status_code=201)
def create_application(body: ApplicationIn, db: Session = Depends(get_db)):
    if not db.get(Posting, body.posting_id):
        raise HTTPException(404, "posting not found")
    if db.scalar(select(Application).where(Application.posting_id == body.posting_id)):
        raise HTTPException(409, "application for this posting already exists")
    a = Application(posting_id=body.posting_id, stage=body.stage.value, notes=body.notes)
    a.events.append(StageEvent(from_stage=None, to_stage=body.stage.value))
    db.add(a)
    db.commit()
    return a


@app.get("/applications", response_model=list[ApplicationOut])
def list_applications(stage: Stage | None = None, db: Session = Depends(get_db)):
    q = select(Application).order_by(Application.updated_at.desc())
    if stage:
        q = q.where(Application.stage == stage.value)
    return db.scalars(q).all()


@app.patch("/applications/{app_id}", response_model=ApplicationOut)
def update_application(app_id: int, body: ApplicationPatch, db: Session = Depends(get_db)):
    a = db.get(Application, app_id)
    if not a:
        raise HTTPException(404, "application not found")
    if body.stage and body.stage.value != a.stage:
        if body.stage not in TRANSITIONS[Stage(a.stage)]:
            raise HTTPException(422, f"cannot move from {a.stage} to {body.stage.value}")
        a.events.append(StageEvent(from_stage=a.stage, to_stage=body.stage.value))
        a.stage = body.stage.value
    if body.notes is not None:
        a.notes = body.notes
    a.updated_at = utcnow()
    db.commit()
    return a


@app.get("/funnel")
def funnel(db: Session = Depends(get_db)) -> dict:
    """How many applications ever reached each stage, and conversion from applied."""
    reached = dict(
        db.execute(
            select(StageEvent.to_stage, func.count(func.distinct(StageEvent.application_id))).group_by(
                StageEvent.to_stage
            )
        ).all()
    )
    # An offer or interview implies the application was sent, even if logged late.
    applied = len(
        set(
            db.scalars(
                select(StageEvent.application_id).where(StageEvent.to_stage.in_(["applied", "interview", "offer"]))
            ).all()
        )
    )
    interview = len(
        set(db.scalars(select(StageEvent.application_id).where(StageEvent.to_stage.in_(["interview", "offer"]))).all())
    )
    counts = {s.value: reached.get(s.value, 0) for s in Stage}
    counts["applied"], counts["interview"] = applied, interview

    def rate(n):
        return round(n / applied, 3) if applied else None

    return {"reached": counts, "interview_rate": rate(interview), "offer_rate": rate(counts["offer"])}
