"""Collectors only use public, unauthenticated job-board APIs that the
ATS vendors publish for exactly this purpose. No logins, no scraping."""

import time
from dataclasses import dataclass

import httpx

USER_AGENT = "job-match-engine/0.1 (+https://github.com/ManasPl/job-match-engine)"


@dataclass
class RawPosting:
    source: str
    external_id: str
    company: str
    title: str
    location: str
    url: str
    description_html: str


def get_json(url: str, retries: int = 3, backoff: float = 1.0, client: httpx.Client | None = None):
    """GET with retry on network errors and 5xx/429. Returns None on 404
    (wrong board slug), raises after the last failed attempt otherwise."""
    own = client is None
    client = client or httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT})
    try:
        for attempt in range(retries):
            try:
                r = client.get(url)
                if r.status_code == 404:
                    return None
                if r.status_code in (429,) or r.status_code >= 500:
                    raise httpx.HTTPStatusError("retryable", request=r.request, response=r)
                r.raise_for_status()
                return r.json()
            except (httpx.TransportError, httpx.HTTPStatusError):
                if attempt == retries - 1:
                    raise
                time.sleep(backoff * 2**attempt)
    finally:
        if own:
            client.close()
