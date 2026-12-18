import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{ROOT / 'jobs.db'}")
PROFILE_PATH = Path(os.environ.get("PROFILE_PATH", ROOT / "profile.json"))
if not PROFILE_PATH.exists():
    PROFILE_PATH = ROOT / "data" / "profile.example.json"
SKILLS_PATH = ROOT / "data" / "skills.json"
COMPANIES_PATH = ROOT / "data" / "companies.json"
