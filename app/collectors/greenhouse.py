from app.collectors.base import RawPosting, get_json


def parse_greenhouse(company: str, slug: str, data: dict) -> list[RawPosting]:
    return [
        RawPosting(
            source="greenhouse",
            external_id=f"{slug}-{j['id']}",
            company=company,
            title=j.get("title", ""),
            location=(j.get("location") or {}).get("name", "") or "",
            url=j.get("absolute_url", ""),
            description_html=j.get("content", "") or "",
        )
        for j in data.get("jobs", [])
    ]


def fetch_greenhouse(company: str, slug: str, client=None) -> list[RawPosting]:
    data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true", client=client)
    return parse_greenhouse(company, slug, data) if data else []
