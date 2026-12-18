# Plan

## Where this fits

Five portfolio projects, built in this order:

| # | Project | Status | Why |
| --- | --- | --- | --- |
| 5 | **Job match engine** (this repo), classic vs Claude | Week 2 in progress | Useful now, smaller than #1, gives both an engineering story and an AI evaluation story |
| 1 | Ride-sharing dispatch backend | Not started | The large backend piece: geospatial matching, concurrency, event-driven design |
| 3 | Mini distributed task scheduler | Not started | Data-engineering roles: DAGs, locking, idempotency, worker failure recovery |
| 2 | Web crawler and search engine | Not started | Reuses BM25 from this repo; robots.txt, rate limits, inverted index |
| 4 | Key-value store (LSM tree) | Not started | Hardest; WAL, memtable, SSTables, compaction, crash tests |

Existing repos that already cover part of this ground: `Job-FInder` (scheduled ATS sourcing with rule and Claude scoring) and `webhook-backend` (queues, retries with backoff, idempotent intake).

## Job match engine: week by week

**Week 1: classic pipeline (done)**
- Greenhouse and Lever collectors with retry and backoff; manual paste endpoint.
- HTML cleanup, de-duplication key, idempotent upsert.
- Rule-based extraction: skills dictionary with aliases, minimum years, salary in LPA, remote.
- BM25 plus weighted features, explanations, hard filters.
- Application tracker with stage-transition rules and an append-only history; funnel endpoint.
- 24 tests, run on SQLite and Postgres in CI; Docker Compose.

**Week 2: labelled evaluation set (in progress)**
- Done: Ashby collector and 16 more companies (29 in total, about 4,300 postings); sampling command and a keyboard-driven labelling page.
- Label 120 real postings as `apply`, `stretch` or `skip`, with a one-line reason. Store labels in `data/labels.jsonl` keyed by dedupe key.
- `app/eval.py`: precision and recall for `apply`, confusion matrix across the three labels, Spearman correlation of score with label, latency per posting.
- Tune the classic weights only on a training split; report on a held-out split.

**Week 3: Version B with Claude**
- `app/matching/llm.py` with the same interface as the classic matcher.
- Structured output checked against a Pydantic schema: skills, seniority, minimum years, red flags, salary signals, fit decision and reasons.
- Retries with backoff, a cache keyed by posting hash and prompt version, and a token and cost ledger per call.
- Grounding check: every claim about the candidate must map to a fact in `profile.json`; drafts that invent experience are rejected.

**Week 4: comparison and front end**
- Run both versions on the held-out set: accuracy, latency and cost per posting, plus where each one fails.
- Hybrid: classic filter first, Claude only on the borderline band. Measure how much cost it saves for how much accuracy.
- Small dashboard: ranked list, missing skills, funnel.
- Write-up: "Classic versus LLM matching, and when each wins".

**Later**
- Daily scheduled collection, more boards (Ashby, Workable public APIs).
- Cover-letter and application-note drafts in Version B, checked against profile facts.
