# Job Match Engine

Collects job postings from public job-board APIs, extracts structured fields, ranks them against a candidate profile and tracks applications through a hiring funnel.

It is built in two versions to compare them on the same labelled data:

- **Version A, classic (done):** rules, a skills dictionary and BM25. Fast, free, deterministic and explainable.
- **Version B, Claude (next):** Claude reads each posting and returns schema-checked JSON, a fit assessment and interview-prep notes, with retries, caching and cost tracking.

The point of the project is the comparison: accuracy, speed and cost per posting for both versions against postings I labelled by hand.

## Architecture

```
 Greenhouse API ─┐
 Lever API ──────┤
 Ashby API ──────┼─▶ collectors ─▶ normalize ─▶ extract ─▶ upsert (dedupe) ─▶ Postgres
 pasted postings ┘   (retry,       (HTML to     (skills,     by company +          │
                      backoff)      text)        years, pay)  title + city         │
                                                                                   ▼
                    profile.json ─────────────▶ matcher (A: BM25 + rules) ─▶ FastAPI ─▶ /matches
                                                         (B: Claude, next)          /applications
                                                                                    /funnel
```

- **Collectors** use only the public, unauthenticated board APIs that Greenhouse, Lever and Ashby publish for this purpose. No logins and no scraping of sites that forbid it.
- **De-duplication** hashes company, normalized title and normalized city, so reposts and cross-posts collapse to one row. Re-running a collection is idempotent.
- **Stage history** is append-only (`stage_events`), so the funnel is computed from real transitions, and illegal moves such as `saved → offer` are rejected.

## How the classic score works

```
score = 100 × (0.45 skills + 0.20 text + 0.20 experience + 0.10 location + 0.05 salary)
```

| Part | How it is computed |
| --- | --- |
| skills | Share of the posting's skills you have, weighted by your strength in each (1 to 3), smoothed so a posting naming one skill can't score a perfect match |
| text | Okapi BM25 of your profile against the posting, scaled within the batch |
| experience | 1 when the posting's minimum years is at or below yours, falling to 0 at three years over |
| location, salary | 1 when they fit or the posting doesn't say |

Each match returns the matched and missing skills and plain-language reasons, for example `asks for 3+ years, you have 2`. Hard filters (seniority words in the title, wrong city) mark a posting ineligible but keep its score, so the evaluation can see what was cut.

## Run it

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
cp data/profile.example.json profile.json      # edit with your own skills (gitignored)

.venv/bin/python -m app.cli collect             # fetch boards in data/companies.json
.venv/bin/python -m app.cli rank                # top eligible matches
.venv/bin/python -m app.cli rank --all          # include filtered-out postings with the reason
.venv/bin/uvicorn app.api:app --reload          # API docs at http://localhost:8000/docs
```

With Docker and Postgres:

```bash
docker compose up -d db api                     # API on :8000, Postgres on :5434
docker compose run --rm collect                 # one collection run
```

## Labelling postings for evaluation

```bash
.venv/bin/python -m app.cli sample -n 120       # pick postings to label
.venv/bin/uvicorn app.api:app                   # then open http://localhost:8000/label
```

The page shows one posting at a time. Press A (apply), S (stretch) or K (skip) and add an optional reason. Labels go to `data/labels.jsonl`; relabelling appends and the latest wins.

The sample is drawn with a filter both versions share (India or open-remote location, technical title, not staff or manager level), not with either version's decision, so the test set does not favour one of them. It is spread across score bands and capped at 10 postings per company. The page never shows the engine's score, so it can't sway the labels.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/postings` | Stored postings, newest first |
| POST | `/postings` | Add a posting by pasting its text |
| GET | `/matches` | Ranked matches with reasons (`include_ineligible=true` for all) |
| POST | `/applications` | Start tracking a posting |
| PATCH | `/applications/{id}` | Move stage or edit notes; invalid transitions return 422 |
| GET | `/funnel` | Count reaching each stage, interview and offer rates |

## Tests

```bash
.venv/bin/pytest                                            # SQLite in memory
TEST_DATABASE_URL=postgresql+psycopg://jobs:jobs@localhost:5434/jobs .venv/bin/pytest   # throwaway Postgres DB: tables are dropped
```

CI runs lint and the full suite on both SQLite and Postgres.

## Roadmap

See [docs/PLAN.md](docs/PLAN.md).
