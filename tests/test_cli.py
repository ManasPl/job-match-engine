import json

from app import cli
from app.collectors import parse_greenhouse, parse_lever
from app.pipeline.ingest import upsert


def test_collect_one_board_only(monkeypatch, tmp_path, session_factory):
    companies = [
        {"name": "Acme", "slug": "acme", "ats": "greenhouse"},
        {"name": "Beta", "slug": "beta", "ats": "lever"},
    ]
    path = tmp_path / "companies.json"
    path.write_text(json.dumps(companies))
    called = []
    monkeypatch.setattr(cli, "COMPANIES_PATH", path)
    monkeypatch.setattr(cli, "SessionLocal", session_factory)
    monkeypatch.setattr(cli, "init_db", lambda: None)
    monkeypatch.setattr(
        cli,
        "FETCHERS",
        {"greenhouse": lambda n, s: called.append(n) or [], "lever": lambda n, s: called.append(n) or []},
    )
    cli.collect("lever")
    assert called == ["Beta"]
    cli.collect()
    assert called == ["Beta", "Acme", "Beta"]


def test_report_is_named_by_india_date_and_replaced_on_rerun(monkeypatch, tmp_path, session_factory, fixture_json):
    with session_factory() as s:
        upsert(
            s,
            parse_greenhouse("Acme", "acme", fixture_json("greenhouse.json"))
            + parse_lever("Beta", "beta", fixture_json("lever.json")),
        )
    monkeypatch.setattr(cli, "SessionLocal", session_factory)
    monkeypatch.setattr(cli, "init_db", lambda: None)
    monkeypatch.setattr(cli, "REPORTS", tmp_path)

    # 20:00 UTC on the 22nd is 01:30 on the 23rd in India.
    out = cli.report("2026-12-22T20:00:00+00:00", limit=25)
    assert out.name == "2026-12-23.md"
    first = out.read_text()
    assert first.startswith("# Job matches for 23 December 2026")

    cli.report("2026-12-22T20:00:00+00:00", limit=25)  # a retried task
    assert out.read_text() == first
    assert sorted(p.name for p in tmp_path.iterdir()) == ["2026-12-23.md"]  # no leftover temp file
