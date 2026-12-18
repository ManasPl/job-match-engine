import json
from dataclasses import dataclass, field
from pathlib import Path

from app.config import PROFILE_PATH


@dataclass
class Profile:
    years_experience: float
    skills: dict[str, int]  # canonical skill -> strength 1..3
    target_titles: list[str] = field(default_factory=list)
    exclude_titles: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    min_salary_lpa: float | None = None
    summary: str = ""

    @classmethod
    def load(cls, path: Path = PROFILE_PATH) -> "Profile":
        d = json.loads(Path(path).read_text())
        return cls(
            years_experience=d["years_experience"],
            skills={k.lower(): v for k, v in d["skills"].items()},
            target_titles=[t.lower() for t in d.get("target_titles", [])],
            exclude_titles=[t.lower() for t in d.get("exclude_titles", [])],
            locations=[loc.lower() for loc in d.get("locations", [])],
            min_salary_lpa=d.get("min_salary_lpa"),
            summary=d.get("summary", ""),
        )
