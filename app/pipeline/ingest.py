from sqlalchemy import select
from sqlalchemy.orm import Session

from app.collectors.base import RawPosting
from app.models import Posting, utcnow
from app.pipeline.extract import extract_min_years, extract_salary_lpa, extract_skills, is_remote
from app.pipeline.normalize import dedupe_key, html_to_text


def to_posting_fields(raw: RawPosting) -> dict:
    text = html_to_text(raw.description_html)
    return {
        "source": raw.source,
        "external_id": raw.external_id,
        "dedupe_key": dedupe_key(raw.company, raw.title, raw.location),
        "company": raw.company,
        "title": raw.title.strip(),
        "location": raw.location.strip(),
        "url": raw.url,
        "description": text,
        "skills": extract_skills(raw.title + "\n" + text),
        "min_years": extract_min_years(text),
        "salary_lpa": extract_salary_lpa(text),
        "remote": is_remote(raw.location, text),
    }


def upsert(session: Session, raws: list[RawPosting]) -> dict[str, int]:
    """Insert new postings, refresh ones already seen. Idempotent: running
    the same batch twice changes nothing but last_seen."""
    stats = {"new": 0, "updated": 0, "duplicates_in_batch": 0}
    seen: set[str] = set()
    for raw in raws:
        fields = to_posting_fields(raw)
        key = fields["dedupe_key"]
        if key in seen:
            stats["duplicates_in_batch"] += 1
            continue
        seen.add(key)
        existing = session.scalar(select(Posting).where(Posting.dedupe_key == key))
        if existing:
            for k, v in fields.items():
                setattr(existing, k, v)
            existing.last_seen = utcnow()
            stats["updated"] += 1
        else:
            session.add(Posting(**fields))
            stats["new"] += 1
    session.commit()
    return stats
