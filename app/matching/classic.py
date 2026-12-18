"""Version A: explainable match score with no LLM.

score = 100 * (0.45 skills + 0.20 text + 0.20 experience + 0.10 location + 0.05 salary)

- skills: weighted share of the posting's skills that the profile has
  (profile strength 1..3 gives partial credit), smoothed so a posting
  that names only one or two skills cannot score a perfect match.
- text: BM25 of the profile (summary + skills) against the posting,
  scaled to 0..1 within the batch being ranked.
- experience: 1 when the posting's minimum years is at or below the
  profile's, then falls off linearly to 0 at three years over.
- location/salary: 1 when they fit or when the posting does not say.

Hard filters (excluded title words, location mismatch) set eligible=False
but the score is still reported, so the evaluation can see what was cut.
"""

from dataclasses import asdict, dataclass

from app.matching.bm25 import BM25, tokenize
from app.pipeline.normalize import normalize_location
from app.profile import Profile

SKILL_PRIOR = 3
WEIGHTS = {"skills": 0.45, "text": 0.20, "experience": 0.20, "location": 0.10, "salary": 0.05}


@dataclass
class PostingView:
    """The fields the matcher needs, independent of the ORM."""

    id: int | str
    title: str
    location: str
    text: str
    skills: list[str]
    min_years: float | None
    salary_lpa: float | None
    remote: bool


@dataclass
class Match:
    posting_id: int | str
    score: float
    eligible: bool
    decision: str  # apply | stretch | skip
    matched_skills: list[str]
    missing_skills: list[str]
    components: dict[str, float]
    reasons: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def _experience_fit(min_years: float | None, have: float) -> float:
    if min_years is None:
        return 0.8  # unknown: mildly positive, not perfect
    gap = min_years - have
    return 1.0 if gap <= 0 else max(0.0, 1 - gap / 3)


def _location_fit(p: PostingView, prof: Profile) -> float:
    if not prof.locations or not p.location.strip():
        return 1.0
    loc = normalize_location(p.location)
    if p.remote and "remote" in prof.locations:
        return 1.0
    return 1.0 if any(normalize_location(want) in loc for want in prof.locations) else 0.0


def _salary_fit(salary: float | None, floor: float | None) -> float:
    if salary is None or floor is None:
        return 1.0
    return 1.0 if salary >= floor else max(0.0, salary / floor)


def _decide(score: float, eligible: bool) -> str:
    if not eligible:
        return "skip"
    if score >= 65:
        return "apply"
    if score >= 45:
        return "stretch"
    return "skip"


def rank(postings: list[PostingView], prof: Profile) -> list[Match]:
    query = tokenize(prof.summary + " " + " ".join(prof.skills))
    bm = BM25([tokenize(p.title + " " + p.text) for p in postings])
    raw = bm.scores(query)
    top = max(raw, default=0.0) or 1.0

    out = []
    for p, r in zip(postings, raw, strict=True):
        wanted = set(p.skills)
        matched = sorted(s for s in wanted if s in prof.skills)
        missing = sorted(wanted - set(matched))
        # Smoothed coverage: a posting naming one skill we have is weak evidence,
        # so pretend it also named SKILL_PRIOR skills at half credit.
        have = sum(min(prof.skills[s], 3) / 3 for s in matched)
        skills = (have + 0.5 * SKILL_PRIOR) / (len(wanted) + SKILL_PRIOR)

        comp = {
            "skills": round(skills, 3),
            "text": round(r / top, 3),
            "experience": round(_experience_fit(p.min_years, prof.years_experience), 3),
            "location": _location_fit(p, prof),
            "salary": round(_salary_fit(p.salary_lpa, prof.min_salary_lpa), 3),
        }
        score = round(100 * sum(WEIGHTS[k] * v for k, v in comp.items()), 1)

        reasons, title = [], p.title.lower()
        eligible = True
        if prof.target_titles and not any(t in title for t in prof.target_titles):
            reasons.append("title is outside target roles")
            eligible = False
        if any(x in title for x in prof.exclude_titles):
            reasons.append("title has an excluded seniority word")
            eligible = False
        if comp["location"] == 0:
            reasons.append(f"location '{p.location}' is not in your list")
            eligible = False
        if p.min_years is not None and p.min_years > prof.years_experience:
            reasons.append(f"asks for {p.min_years:g}+ years, you have {prof.years_experience:g}")
        if p.salary_lpa is not None and prof.min_salary_lpa and p.salary_lpa < prof.min_salary_lpa:
            reasons.append(f"pay {p.salary_lpa:g} LPA is under your floor")
        if matched:
            reasons.append(f"{len(matched)}/{len(wanted)} listed skills match")

        out.append(Match(p.id, score, eligible, _decide(score, eligible), matched, missing, comp, reasons))
    return sorted(out, key=lambda m: (m.eligible, m.score), reverse=True)
