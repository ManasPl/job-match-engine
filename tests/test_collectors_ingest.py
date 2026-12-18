from sqlalchemy import func, select

from app.collectors import parse_greenhouse, parse_lever
from app.models import Posting
from app.pipeline.ingest import upsert


def test_parse_and_ingest_is_idempotent(fixture_json, session_factory):
    raws = parse_greenhouse("Acme", "acme", fixture_json("greenhouse.json")) + parse_lever(
        "Beta", "beta", fixture_json("lever.json")
    )
    assert len(raws) == 3
    with session_factory() as s:
        assert upsert(s, raws)["new"] == 3
        assert upsert(s, raws) == {"new": 0, "updated": 3, "duplicates_in_batch": 0}
        assert s.scalar(select(func.count()).select_from(Posting)) == 3

        gh = s.scalar(select(Posting).where(Posting.external_id == "acme-101"))
        assert gh.min_years == 1
        assert {"python", "redis", "postgresql", "kafka", "docker"} <= set(gh.skills)
        assert "<" not in gh.description

        lv = s.scalar(select(Posting).where(Posting.source == "lever"))
        assert lv.min_years == 2 and lv.salary_lpa == 12
        assert {"bigquery", "etl", "node.js", "sql"} <= set(lv.skills)


def test_parse_ashby_skips_unlisted_and_marks_remote(fixture_json):
    from app.collectors import parse_ashby

    raws = parse_ashby("Zed", "zed", fixture_json("ashby.json"))
    assert [r.external_id for r in raws] == ["zed-u1", "zed-u3"]
    assert raws[0].location == "Bengaluru / Pune"
    assert raws[1].location == "India (Remote)"
