from app.collectors.ashby import fetch_ashby, parse_ashby
from app.collectors.base import RawPosting
from app.collectors.greenhouse import fetch_greenhouse, parse_greenhouse
from app.collectors.lever import fetch_lever, parse_lever

FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby}

__all__ = ["RawPosting", "FETCHERS", "parse_ashby", "parse_greenhouse", "parse_lever"]
