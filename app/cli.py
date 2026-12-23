"""python -m app.cli collect [--ats greenhouse|lever|ashby] | rank | report | sample"""

import argparse
import json
import os
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

from app.collectors import FETCHERS
from app.config import COMPANIES_PATH, ROOT
from app.db import SessionLocal, init_db
from app.pipeline.ingest import upsert
from app.profile import Profile
from app.service import rank_postings

IST = timezone(timedelta(hours=5, minutes=30))
REPORTS = ROOT / "data" / "reports"


def collect(ats: str | None = None) -> None:
    """Collect every company, or only those on one job board (the scheduler runs one task per board)."""
    init_db()
    companies = [c for c in json.loads(COMPANIES_PATH.read_text()) if ats is None or c["ats"] == ats]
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


def report(when: str | None, limit: int) -> Path:
    """Write the day's ranked postings to data/reports/YYYY-MM-DD.md. The date is the run's
    date in India. Written to a temporary file and renamed, so a retried run replaces the
    report whole and never leaves half of one."""
    day = (datetime.fromisoformat(when) if when else datetime.now(UTC)).astimezone(IST).date()
    init_db()
    with SessionLocal() as s:
        rows = rank_postings(s, Profile.load(), limit=limit)
    lines = [
        f"# Job matches for {day:%d %B %Y}",
        "",
        f"{len(rows)} eligible postings, best first.",
        "",
        "| Score | Decision | Company | Role | Location | Missing skills |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for p, m in rows:
        title = p.title.replace("|", "/")
        role = f"[{title}]({p.url})" if p.url else title
        lines.append(
            f"| {m.score:.1f} | {m.decision} | {p.company} | {role} | {p.location.replace('|', '/')} | "
            f"{', '.join(m.missing_skills[:4]) or 'none'} |"
        )
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / f"{day.isoformat()}.md"
    tmp = out.with_suffix(".md.tmp")
    tmp.write_text("\n".join(lines) + "\n")
    os.replace(tmp, out)  # atomic on the same filesystem
    print(f"{len(rows)} postings written to {out}")
    return out


def sample(n: int, per_company: int) -> None:
    from app.labels import QUEUE_PATH, build_queue

    init_db()
    with SessionLocal() as s:
        keys = build_queue(s, Profile.load(), n=n, per_company=per_company)
    print(f"{len(keys)} postings queued in {QUEUE_PATH}. Start the API and open http://localhost:8000/label")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--ats", choices=sorted(FETCHERS), help="only companies on this job board")
    r = sub.add_parser("rank")
    r.add_argument("-n", type=int, default=20)
    r.add_argument("--all", action="store_true", help="include ineligible postings with the reason")
    rp = sub.add_parser("report", help="write the ranked postings to data/reports/<date>.md")
    rp.add_argument("--date", help="ISO date-time of the run (default now); the report is named by its date in India")
    rp.add_argument("-n", type=int, default=25)
    sm = sub.add_parser("sample", help="pick postings to label by hand")
    sm.add_argument("-n", type=int, default=120)
    sm.add_argument("--per-company", type=int, default=10)
    a = ap.parse_args()
    if a.cmd == "collect":
        collect(a.ats)
    elif a.cmd == "report":
        report(a.date, a.n)
    elif a.cmd == "rank":
        show_rank(a.n, a.all)
    else:
        sample(a.n, a.per_company)


if __name__ == "__main__":
    main()
