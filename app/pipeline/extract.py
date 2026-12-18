"""Rule-based field extraction (the "classic" version: no LLM)."""

import json
import re
from functools import lru_cache
from pathlib import Path

from app.config import SKILLS_PATH

_NUM = r"(\d{1,2}(?:\.\d)?)"
# "2+ years", "1-3 years", "1 to 3 yrs", "minimum 2 years", "at least 3 years"
_YEARS = re.compile(
    rf"(?:minimum|min\.?|at least|over)?\s*{_NUM}\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*{_NUM}\s*)?\+?\s*(?:years?|yrs?)\b"
    r"(?:\s+of)?(?:\s+\w+){0,4}?\s+(?:experience|exp)\b",
    re.IGNORECASE,
)
# "3+ years in backend", "2 years of Python", "4 yrs working with ..."
_YEARS_CONTEXT = re.compile(
    rf"{_NUM}\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*{_NUM}\s*)?\+?\s*(?:years?|yrs?)\s+(?:in|of|with|working|building|developing|hands-on)\b",
    re.IGNORECASE,
)
_YEARS_LOOSE = re.compile(rf"{_NUM}\s*(?:\+|plus)?\s*(?:(?:-|–|to)\s*{_NUM})?\s*(?:years?|yrs?)", re.IGNORECASE)
_LPA = re.compile(
    r"(?:₹|rs\.?|inr)?\s*(\d{1,3}(?:\.\d+)?)\s*(?:-|–|to)?\s*(\d{1,3}(?:\.\d+)?)?\s*(?:lpa|lakhs?(?: per annum)?)",
    re.IGNORECASE,
)
_REMOTE = re.compile(r"\b(remote|work from home|wfh|anywhere)\b", re.IGNORECASE)


@lru_cache(maxsize=4)
def load_skills(path: str = str(SKILLS_PATH)) -> dict[str, list[str]]:
    """canonical skill -> list of aliases (the canonical name is always an alias)."""
    data = json.loads(Path(path).read_text())
    return {k: sorted({k.lower(), *[a.lower() for a in v]}) for k, v in data.items()}


@lru_cache(maxsize=4)
def _skill_patterns(path: str = str(SKILLS_PATH)) -> list[tuple[str, re.Pattern]]:
    out = []
    for canon, aliases in load_skills(path).items():
        alt = "|".join(re.escape(a) for a in sorted(aliases, key=len, reverse=True))
        # Custom word boundaries so "c++", "node.js" and ".net" match but "java" does not match "javascript".
        out.append((canon, re.compile(rf"(?<![\w+#.]){'(?:' + alt + ')'}(?![\w+#])", re.IGNORECASE)))
    return out


def extract_skills(text: str) -> list[str]:
    return sorted({canon for canon, pat in _skill_patterns() if pat.search(text)})


def extract_min_years(text: str) -> float | None:
    """Lowest experience requirement mentioned near the word "experience".
    Falls back to any "N years" phrase only if none is tied to experience."""
    hits = [float(m.group(1)) for pat in (_YEARS, _YEARS_CONTEXT) for m in pat.finditer(text)]
    if not hits:
        hits = [float(m.group(1)) for m in _YEARS_LOOSE.finditer(text)]
    hits = [h for h in hits if h <= 20]
    return min(hits) if hits else None


def extract_salary_lpa(text: str) -> float | None:
    vals = [float(m.group(1)) for m in _LPA.finditer(text)]
    vals = [v for v in vals if 1 <= v <= 300]
    return min(vals) if vals else None


def is_remote(location: str, text: str = "") -> bool:
    return bool(_REMOTE.search(location) or _REMOTE.search(text[:500]))
