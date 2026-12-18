"""Hand labels for evaluation.

The labelling sample is drawn with a filter that both matcher versions
share (India or open remote, technical title, not staff or manager level), not with either matcher's
decision, so the test set does not favour one version. It is spread
across classic-score bands so easy and hard cases are both covered,
and capped per company so one large employer cannot dominate it.
"""

import json
import random
import re
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import ROOT
from app.matching.classic import rank
from app.models import Posting
from app.pipeline.normalize import normalize_location
from app.profile import Profile
from app.service import view

LABELS_PATH = ROOT / "data" / "labels.jsonl"
QUEUE_PATH = ROOT / "data" / "label_queue.json"
LABELS = ("apply", "stretch", "skip")

TECH_TITLE = re.compile(
    r"\b(engineer|engineering|developer|sde|sdet|programmer|backend|back-end|platform|data|software|sre|devops)\b",
    re.I,
)
# Titles that are clearly out of reach at two years. "Senior" is left in on
# purpose: some senior postings ask for only three years, which is a real
# judgment call and worth having in the test set.
TOO_SENIOR = re.compile(r"\b(staff|principal|distinguished|director|manager|head|vp|vice president|chief)\b", re.I)
INDIA = ("india", "bangalore", "pune", "hyderabad", "mumbai", "chennai", "delhi", "gurgaon", "noida", "kolkata")
# Remote with no country, or a region that includes India.
OPEN_REMOTE = re.compile(
    r"^(remote|anywhere|worldwide|global|apac|asia)( (remote|anywhere|worldwide|global|apac|asia))*$"
)


def location_in_scope(location: str) -> bool:
    loc = normalize_location(location)
    return any(c in loc for c in INDIA) or bool(OPEN_REMOTE.match(loc))


def in_pool(p: Posting) -> bool:
    return bool(TECH_TITLE.search(p.title)) and not TOO_SENIOR.search(p.title) and location_in_scope(p.location)


def build_queue(session: Session, profile: Profile, n: int = 120, per_company: int = 10, seed: int = 7) -> list[str]:
    pool = [p for p in session.scalars(select(Posting)).all() if in_pool(p)]
    by_id = {p.id: p for p in pool}
    matches = rank([view(p) for p in pool], profile)
    rng = random.Random(seed)

    # Three bands by classic score, sampled evenly, so the set is not all obvious skips.
    ordered = sorted(matches, key=lambda m: m.score)
    third = len(ordered) // 3 or 1
    bands = [ordered[:third], ordered[third : 2 * third], ordered[2 * third :]]
    for b in bands:
        rng.shuffle(b)

    picked, per = [], {}
    while len(picked) < n and any(bands):
        for b in bands:
            while b:
                p = by_id[b.pop().posting_id]
                if per.get(p.company, 0) < per_company:
                    per[p.company] = per.get(p.company, 0) + 1
                    picked.append(p.dedupe_key)
                    break
            if len(picked) >= n:
                break
    rng.shuffle(picked)
    QUEUE_PATH.write_text(json.dumps(picked, indent=0))
    return picked


def load_queue() -> list[str]:
    return json.loads(QUEUE_PATH.read_text()) if QUEUE_PATH.exists() else []


def load_labels() -> dict[str, dict]:
    """Latest label per posting; relabelling appends, and the last one wins."""
    out: dict[str, dict] = {}
    if LABELS_PATH.exists():
        for line in LABELS_PATH.read_text().splitlines():
            if line.strip():
                rec = json.loads(line)
                out[rec["dedupe_key"]] = rec
    return out


def save_label(p: Posting, label: str, reason: str = "") -> dict:
    if label not in LABELS:
        raise ValueError(f"label must be one of {LABELS}")
    rec = {
        "dedupe_key": p.dedupe_key,
        "label": label,
        "reason": reason.strip(),
        "company": p.company,
        "title": p.title,
        "url": p.url,
        "labeled_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    with LABELS_PATH.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec
