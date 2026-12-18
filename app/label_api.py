from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import labels as L
from app.deps import get_db
from app.models import Posting

router = APIRouter()
PAGE = Path(__file__).parent / "static" / "label.html"


class LabelIn(BaseModel):
    dedupe_key: str
    label: str
    reason: str = ""


@router.get("/label", include_in_schema=False)
def label_page():
    return FileResponse(PAGE)


@router.get("/label/queue")
def queue() -> dict:
    keys, done = L.load_queue(), L.load_labels()
    return {"keys": keys, "labels": {k: done[k]["label"] for k in keys if k in done}}


@router.get("/label/posting/{key}")
def posting(key: str, db: Session = Depends(get_db)) -> dict:
    p = db.scalar(select(Posting).where(Posting.dedupe_key == key))
    if not p:
        raise HTTPException(404, "posting not in database; run collect again")
    prev = L.load_labels().get(key)
    return {
        "dedupe_key": p.dedupe_key,
        "company": p.company,
        "title": p.title,
        "location": p.location,
        "url": p.url,
        "description": p.description[:8000],
        "label": prev["label"] if prev else None,
        "reason": prev["reason"] if prev else "",
    }


@router.post("/label")
def add_label(body: LabelIn, db: Session = Depends(get_db)) -> dict:
    p = db.scalar(select(Posting).where(Posting.dedupe_key == body.dedupe_key))
    if not p:
        raise HTTPException(404, "posting not found")
    try:
        return L.save_label(p, body.label, body.reason)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
