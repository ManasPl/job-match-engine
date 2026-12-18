from app.collectors.base import RawPosting, get_json


def parse_lever(company: str, slug: str, data: list) -> list[RawPosting]:
    out = []
    for j in data:
        lists = " ".join(f"<h3>{item.get('text', '')}</h3>{item.get('content', '')}" for item in j.get("lists", []))
        out.append(
            RawPosting(
                source="lever",
                external_id=f"{slug}-{j['id']}",
                company=company,
                title=j.get("text", ""),
                location=(j.get("categories") or {}).get("location", "") or "",
                url=j.get("hostedUrl", ""),
                description_html=(j.get("description", "") or "") + lists,
            )
        )
    return out


def fetch_lever(company: str, slug: str, client=None) -> list[RawPosting]:
    data = get_json(f"https://api.lever.co/v0/postings/{slug}?mode=json", client=client)
    return parse_lever(company, slug, data) if data else []
