JD = "Backend role. 1-2 years of experience with Python, Redis, SQL and ETL pipelines on BigQuery."


def add(client, title="Backend Engineer", company="Acme", loc="Pune"):
    r = client.post("/postings", json={"company": company, "title": title, "location": loc, "description": JD})
    assert r.status_code == 201, r.text
    return r.json()


def test_manual_posting_and_matches(client):
    p = add(client)
    assert p["min_years"] == 1 and "redis" in p["skills"]
    assert add(client)["id"] == p["id"]  # same job twice is one row
    add(client, title="Senior Backend Engineer", company="Other")
    m = client.get("/matches").json()
    assert [x["posting"]["id"] for x in m] == [p["id"]]  # senior one filtered out
    assert len(client.get("/matches", params={"include_ineligible": True}).json()) == 2


def test_application_lifecycle_and_funnel(client):
    a_id = client.post("/applications", json={"posting_id": add(client)["id"]}).json()["id"]
    b_id = client.post("/applications", json={"posting_id": add(client, company="B")["id"], "stage": "applied"}).json()[
        "id"
    ]

    assert (
        client.patch(f"/applications/{a_id}", json={"stage": "offer"}).status_code == 422
    )  # saved -> offer not allowed
    for st in ("applied", "interview"):
        assert client.patch(f"/applications/{a_id}", json={"stage": st}).json()["stage"] == st
    client.patch(f"/applications/{b_id}", json={"stage": "rejected", "notes": "no reply"})

    f = client.get("/funnel").json()
    assert f["reached"]["applied"] == 2 and f["reached"]["interview"] == 1 and f["reached"]["rejected"] == 1
    assert f["interview_rate"] == 0.5


def test_duplicate_application_and_missing_posting(client):
    pid = add(client)["id"]
    assert client.post("/applications", json={"posting_id": pid}).status_code == 201
    assert client.post("/applications", json={"posting_id": pid}).status_code == 409
    assert client.post("/applications", json={"posting_id": 999}).status_code == 404
