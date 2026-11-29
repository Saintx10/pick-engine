"""API-Football (v3) client with a hard daily request budget and a
per-day disk cache, so a re-run never spends requests twice."""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

from .config import DAILY_REQUEST_BUDGET

BASE = "https://v3.football.api-sports.io"
ROOT = Path(__file__).resolve().parents[1]


STOP = ROOT / "data" / "state" / "api_football_stop.json"


class BudgetExceeded(RuntimeError):
    pass


class ApiFootball:
    def __init__(self, key: str | None = None, day: str | None = None,
                 budget: int = DAILY_REQUEST_BUDGET):
        self.key = key or os.environ.get("API_FOOTBALL_KEY", "")
        self.day = day or date.today().isoformat()
        self.cache = ROOT / "data" / "cache" / self.day
        self.cache.mkdir(parents=True, exist_ok=True)
        self.ledger = self.cache / "_requests.json"
        self.used = json.loads(self.ledger.read_text())["used"] if self.ledger.exists() else 0
        self.budget = budget
        if STOP.exists() and json.loads(STOP.read_text()).get("day") == self.day:
            self.budget = 0           # refused earlier today: don't knock again
            return
        self._sync_with_server()

    def _sync_with_server(self):
        """Ask API-Football how many requests today has used (this call is
        free), so separate runs in one day share the budget correctly."""
        if not self.key:
            return
        try:
            req = urllib.request.Request(f"{BASE}/status", headers={"x-apisports-key": self.key})
            with urllib.request.urlopen(req, timeout=20) as r:
                body = json.loads(r.read())
            reqs = body["response"]["requests"]
            self.used = max(self.used, int(reqs["current"]))
            self.budget = min(self.budget, int(reqs["limit_day"]))
            if body.get("response", {}).get("subscription", {}).get("active") is False or body.get("errors"):
                self.budget = 0   # a suspended or inactive account: spend nothing
            from . import db
            with db.session() as c:
                db.spend(c, "api_football", set_used=self.used)
        except Exception as exc:
            print("Could not read request count from API-Football:", exc)

    @property
    def remaining(self) -> int:
        return self.budget - self.used

    def get(self, endpoint: str, reserve: int = 0, **params) -> list:
        name = endpoint.strip("/").replace("/", "_") + "_" + "_".join(
            f"{k}-{v}" for k, v in sorted(params.items()))
        name = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)
        path = self.cache / f"{name}.json"
        if path.exists():
            return json.loads(path.read_text())
        if self.remaining - reserve <= 0:
            raise BudgetExceeded(f"{endpoint} {params}: {self.used}/{self.budget} used")
        if not self.key:
            raise RuntimeError("API_FOOTBALL_KEY is not set")
        url = f"{BASE}/{endpoint.strip('/')}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"x-apisports-key": self.key})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = json.loads(r.read())
        self.used += 1
        self.ledger.write_text(json.dumps({"used": self.used}))
        try:  # quota log + immutable raw archive
            from . import db
            with db.session() as c:
                db.spend(c, "api_football")
                db.archive(c, "api_football", f"{endpoint}?{urllib.parse.urlencode(params)}", body.get("response"))
        except Exception as exc:
            print("archive failed:", exc)
        if body.get("errors"):
            errs = body["errors"]
            if isinstance(errs, dict) and ("access" in errs or "token" in errs):
                # the account refuses us: stop at once, for the whole day, instead of
                # knocking dozens more times (that looks like abuse)
                self.budget = 0
                STOP.write_text(json.dumps({"day": self.day, "why": errs}))
            raise RuntimeError(f"API-Football error on {endpoint}: {errs}")
        out = body.get("response", [])
        # follow pagination (each page costs a request)
        paging = body.get("paging") or {}
        page, total = paging.get("current", 1), paging.get("total", 1)
        while page < total and self.remaining - reserve > 0:
            page += 1
            time.sleep(6.5)  # free plan: 10 requests per minute
            more = self.get(endpoint, reserve=reserve, **{**params, "page": page})
            out.extend(more)
        path.write_text(json.dumps(out))
        time.sleep(6.5)
        return out
