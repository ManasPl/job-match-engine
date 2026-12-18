from app.collectors.base import RawPosting
from app.collectors.greenhouse import fetch_greenhouse, parse_greenhouse
from app.collectors.lever import fetch_lever, parse_lever

FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever}

__all__ = ["FETCHERS", "RawPosting", "parse_greenhouse", "parse_lever"]
