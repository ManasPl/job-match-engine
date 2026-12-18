"""python -m app.cli collect | rank"""

import argparse
import json

from app.collectors import FETCHERS
from app.config import COMPANIES_PATH
from app.db import SessionLocal, init_db
from app.pipeline.ingest import upsert
from app.profile import Profile
from app.service import rank_postings


def collect() -> None:
    init_db()
    companies = json.loads(COMPANIES_PATH.read_text())
    with SessionLocal() as s:
        for c in companies:
            fetch = FETCHERS.get(c["ats"])
            if not fetch:
                continue
            try:
                raws = fetch(c["name"], c["slug"])
            except Exception as e:  # one bad board should not stop the run
                print(f"{c['name']}: failed ({e.__class__.__name__}: {e})")
                continue
            print(f"{c['name']}: {len(raws)} postings, {upsert(s, raws)}")


def show_rank(limit: int, show_all: bool = False) -> None:
    init_db()
    with SessionLocal() as s:
        rows = rank_postings(s, Profile.load(), limit=limit, eligible_only=not show_all)
        if not rows:
            print("No eligible postings. Run `rank --all` to see what was filtered out and why.")
        for p, m in rows:
            missing = ", ".join(m.missing_skills[:4])
            if show_all and not m.eligible:
                print(f"{m.score:5.1f}  skip     {p.company:12.12}  {p.title[:55]:55}  {'; '.join(m.reasons[:2])}")
                continue
            print(f"{m.score:5.1f}  {m.decision:7}  {p.company:12.12}  {p.title[:55]:55}  missing: {missing}")


def sample(n: int, per_company: int) -> None:
    from app.labels import QUEUE_PATH, build_queue

    init_db()
    with SessionLocal() as s:
        keys = build_queue(s, Profile.load(), n=n, per_company=per_company)
    print(f"{len(keys)} postings queued in {QUEUE_PATH}. Start the API and open http://localhost:8000/label")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("collect")
    r = sub.add_parser("rank")
    r.add_argument("-n", type=int, default=20)
    r.add_argument("--all", action="store_true", help="include ineligible postings with the reason")
    sm = sub.add_parser("sample", help="pick postings to label by hand")
    sm.add_argument("-n", type=int, default=120)
    sm.add_argument("--per-company", type=int, default=10)
    a = ap.parse_args()
    if a.cmd == "collect":
        collect()
    elif a.cmd == "rank":
        show_rank(a.n, a.all)
    else:
        sample(a.n, a.per_company)


if __name__ == "__main__":
    main()
