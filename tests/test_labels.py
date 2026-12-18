import pytest

from app import labels as L
from app.collectors.base import RawPosting
from app.pipeline.ingest import upsert
from app.profile import Profile

PROFILE = Profile(years_experience=2, skills={"python": 3}, target_titles=["engineer"], locations=["india"])


@pytest.fixture(autouse=True)
def tmp_label_files(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "LABELS_PATH", tmp_path / "labels.jsonl")
    monkeypatch.setattr(L, "QUEUE_PATH", tmp_path / "queue.json")


def raw(i, company, title, loc):
    return RawPosting("greenhouse", str(i), company, title, loc, "", f"<p>{i} Python SQL role</p>")


def seed(session_factory):
    rows = [raw(i, f"C{i % 3}", f"Backend Engineer {chr(65 + i)}", "Pune, India") for i in range(12)]
    rows += [
        raw(100, "Far", "Backend Engineer", "Berlin"),
        raw(101, "Biz", "Account Executive", "Mumbai"),
        raw(102, "Abroad", "Backend Engineer", "Remote - Canada"),
        raw(103, "Big", "Staff Backend Engineer", "Bengaluru"),
    ]
    with session_factory() as s:
        upsert(s, rows)


def test_queue_uses_shared_pool_and_company_cap(session_factory):
    seed(session_factory)
    with session_factory() as s:
        keys = L.build_queue(s, PROFILE, n=50, per_company=3)
    assert len(keys) == 9  # 3 companies x cap of 3; foreign, sales and staff postings are out
    assert L.load_queue() == keys


def test_label_endpoints_last_label_wins(client, session_factory):
    seed(session_factory)
    with session_factory() as s:
        keys = L.build_queue(s, PROFILE, n=2)
    k = keys[0]
    assert client.get(f"/label/posting/{k}").json()["label"] is None
    assert client.post("/label", json={"dedupe_key": k, "label": "maybe"}).status_code == 422
    client.post("/label", json={"dedupe_key": k, "label": "skip"})
    client.post("/label", json={"dedupe_key": k, "label": "apply", "reason": "good stack"})
    assert client.get("/label/queue").json()["labels"] == {k: "apply"}
    assert client.get(f"/label/posting/{k}").json()["reason"] == "good stack"
    assert client.get("/label").status_code == 200


@pytest.mark.parametrize(
    "loc,ok",
    [
        ("Bengaluru, Karnataka", True),
        ("Remote", True),
        ("Remote - India", True),
        ("APAC (Remote)", True),
        ("Remote - Canada", False),
        ("Remote, Poland", False),
        ("United States (Remote)", False),
    ],
)
def test_location_scope(loc, ok):
    assert L.location_in_scope(loc) is ok
