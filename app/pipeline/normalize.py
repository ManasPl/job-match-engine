import hashlib
import html
import re

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")
_BLOCK = re.compile(r"</?(p|div|li|ul|ol|br|h[1-6]|tr)[^>]*>", re.IGNORECASE)

# Words that change between reposts of the same job but not its meaning.
_TITLE_NOISE = re.compile(r"\b(i{1,3}|iv|\d+|new|urgent|hiring|immediate joiner[s]?)\b|[-–|/(),]", re.IGNORECASE)


def html_to_text(s: str) -> str:
    # Greenhouse double-escapes its HTML, so unescape before and after stripping.
    s = html.unescape(s or "")
    s = _BLOCK.sub("\n", s)
    s = _TAG.sub(" ", s)
    s = html.unescape(s)
    lines = [_WS.sub(" ", line).strip() for line in s.splitlines()]
    return "\n".join(line for line in lines if line)


def normalize_title(title: str) -> str:
    return _WS.sub(" ", _TITLE_NOISE.sub(" ", title.lower())).strip()


_CITY_ALIASES = {
    "bengaluru": "bangalore",
    "gurugram": "gurgaon",
    "bombay": "mumbai",
    "new delhi": "delhi",
    "poona": "pune",
}


def normalize_location(loc: str) -> str:
    loc = loc.lower()
    for alias, canon in _CITY_ALIASES.items():
        loc = loc.replace(alias, canon)
    return _WS.sub(" ", re.sub(r"[^a-z ]", " ", loc)).strip()


def dedupe_key(company: str, title: str, location: str) -> str:
    """Same company + same normalized title + same city counts as one job,
    even when it is reposted with a new id or appears on two boards."""
    raw = "|".join([company.lower().strip(), normalize_title(title), normalize_location(location)])
    return hashlib.sha256(raw.encode()).hexdigest()[:32]
