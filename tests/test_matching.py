from app.matching.bm25 import BM25, tokenize
from app.matching.classic import PostingView, rank
from app.profile import Profile

PROFILE = Profile(
    years_experience=2,
    skills={"python": 3, "redis": 3, "sql": 3, "bigquery": 2, "etl": 3},
    target_titles=["backend", "software engineer", "data engineer"],
    exclude_titles=["senior", "staff"],
    locations=["pune", "bangalore", "remote"],
    min_salary_lpa=8,
    summary="python redis etl pipelines bigquery sql",
)


def pv(i, title, skills, years=None, loc="Pune", text="", salary=None, remote=False):
    return PostingView(i, title, loc, text or " ".join(skills), skills, years, salary, remote)


def test_bm25_prefers_relevant_doc():
    bm = BM25([tokenize("python redis etl"), tokenize("ios swift design")])
    s = bm.scores(tokenize("python etl"))
    assert s[0] > 0 and s[1] == 0


def test_good_fit_ranks_above_poor_fit():
    good = pv(1, "Backend Engineer", ["python", "redis", "sql"], years=1)
    poor = pv(2, "Backend Engineer", ["go", "rust", "kafka"], years=4)
    ranked = rank([poor, good], PROFILE)
    assert [m.posting_id for m in ranked] == [1, 2]
    assert ranked[0].decision == "apply"
    assert ranked[0].matched_skills == ["python", "redis", "sql"]
    assert ranked[1].missing_skills == ["go", "kafka", "rust"]


def test_hard_filters_mark_ineligible_with_reason():
    m = rank([pv(1, "Senior Backend Engineer", ["python"], loc="Delhi")], PROFILE)[0]
    assert not m.eligible and m.decision == "skip"
    assert any("seniority" in r for r in m.reasons)
    assert any("location" in r for r in m.reasons)


def test_remote_posting_is_location_ok():
    m = rank([pv(1, "Software Engineer", ["python"], loc="Anywhere", remote=True)], PROFILE)[0]
    assert m.components["location"] == 1.0


def test_experience_gap_lowers_score():
    a = rank([pv(1, "Backend Engineer", ["python"], years=2)], PROFILE)[0]
    b = rank([pv(1, "Backend Engineer", ["python"], years=5)], PROFILE)[0]
    assert a.score > b.score


def test_city_aliases_match():
    m = rank([pv(1, "Backend Engineer", ["python"], loc="Bengaluru, Karnataka")], PROFILE)[0]
    assert m.components["location"] == 1.0


def test_one_listed_skill_is_not_a_perfect_skill_score():
    one = rank([pv(1, "Backend Engineer", ["python"])], PROFILE)[0]
    four = rank([pv(1, "Backend Engineer", ["python", "redis", "sql", "etl"])], PROFILE)[0]
    assert one.components["skills"] < 1.0
    assert four.components["skills"] > one.components["skills"]
