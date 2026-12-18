from app.collectors.base import RawPosting, get_json


def parse_ashby(company: str, slug: str, data: dict) -> list[RawPosting]:
    out = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""] + [s.get("location", "") for s in j.get("secondaryLocations") or []]
        location = " / ".join(dict.fromkeys(loc for loc in locs if loc))
        if j.get("isRemote") and "remote" not in location.lower():
            location = f"{location} (Remote)".strip()
        out.append(
            RawPosting(
                source="ashby",
                external_id=f"{slug}-{j['id']}",
                company=company,
                title=j.get("title", ""),
                location=location,
                url=j.get("jobUrl", ""),
                description_html=j.get("descriptionHtml", "") or "",
            )
        )
    return out


def fetch_ashby(company: str, slug: str, client=None) -> list[RawPosting]:
    data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", client=client)
    return parse_ashby(company, slug, data) if data else []
