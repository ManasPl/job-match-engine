from sqlalchemy import select
from sqlalchemy.orm import Session

from app.matching.classic import Match, PostingView, rank
from app.models import Posting
from app.profile import Profile


def view(p: Posting) -> PostingView:
    return PostingView(p.id, p.title, p.location, p.description, p.skills or [], p.min_years, p.salary_lpa, p.remote)


def rank_postings(
    session: Session, profile: Profile, limit: int = 50, eligible_only: bool = True
) -> list[tuple[Posting, Match]]:
    postings = session.scalars(select(Posting)).all()
    by_id = {p.id: p for p in postings}
    matches = rank([view(p) for p in postings], profile)
    if eligible_only:
        matches = [m for m in matches if m.eligible]
    return [(by_id[m.posting_id], m) for m in matches[:limit]]
