"""Mechanic: system maintenance.

Checks every moving part the night depends on and says plainly what is broken:
  freshness of the board, tickets and feeds; the models on disk; module self-tests (every pipeline module
  imports); disk use; and, inside GitHub Actions, the workflow runs that failed in the last two days.
"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import urllib.request
from datetime import datetime, timedelta, timezone

from . import ROOT, finding, status, today

MODULES = ("machine.finch", "machine.tickets", "machine.mirror", "machine.blackbox.live2", "machine.sim.live",
           "machine.feeds", "machine.elo", "machine.brain")
RETIRED: set = set()     # the Reader is back on (18 Dec 2026): its silence is a fault again
MODELS = ("data/v1/blackbox/v2-mind-7.pt", "data/v1/blackbox/v2-mind-11.pt", "data/v1/blackbox/nat-mind-7.pt")


def _json(rel: str):
    try:
        return json.loads((ROOT / rel).read_text())
    except Exception:
        return None


def _age_h(iso: str | None) -> float | None:
    if not iso:
        return None
    try:
        t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - t).total_seconds() / 3600
    except Exception:
        return None


def board() -> list[dict]:
    out, day = [], today()
    pk = _json(f"data/picks/{day}.json")
    if not pk:
        out.append(finding("fault", "no board for today", day=day))
    elif not pk.get("fixtures"):
        out.append(finding("watch", "today's board has no fixtures", day=day))
    pub = _json("app/latest.json")
    if not pub or pub.get("date") != day:
        out.append(finding("fault", "the app's board is not today's", has=(pub or {}).get("date")))
    tk = _json("app/tickets.json")
    if not tk or tk.get("today") != day:
        out.append(finding("watch", "tickets are not today's", has=(tk or {}).get("today")))
    return out


def feeds() -> list[dict]:
    out = []
    # only the feeds still delivered (machine/feeds/__main__.py LIMITS), each against its own limits
    from ..feeds.__main__ import LIMITS
    status = _json("data/v1/feeds/status.json") or {}
    for name, (warn, _dark) in LIMITS.items():
        if name in RETIRED:
            continue
        age = _age_h((status.get(name) or {}).get("delivered"))
        if age is None or age > warn * 24 + 12:
            out.append(finding("watch", f"feed '{name}' stale", hours=None if age is None else round(age, 1)))
    mr = _json("data/v1/mirror.json") or {}
    age = _age_h(mr.get("learned_at"))
    if age is None or age > 48:
        out.append(finding("watch", "calibration (mirror) not relearned in 2 days"))
    return out


def models() -> list[dict]:
    return [finding("fault", f"model missing: {m}") for m in MODELS if not (ROOT / m).exists()]


def selftest() -> list[dict]:
    out = []
    for m in MODULES:
        try:
            importlib.import_module(m)
        except Exception as exc:
            out.append(finding("fault", f"module does not load: {m}", error=repr(exc)[:200]))
    return out


def disk() -> tuple[list[dict], dict]:
    u = shutil.disk_usage(ROOT)
    free_gb = u.free / 1e9
    return ([finding("watch", "low disk", free_gb=round(free_gb, 1))] if free_gb < 2 else []), {"free_gb": round(free_gb, 1)}


def workflow_runs() -> tuple[list[dict], list[dict]]:
    tok, repo = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not tok or not repo:
        return [], []
    since = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/actions/runs?per_page=50&created=%3E{since}",
                                 headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"})
    try:
        runs = json.loads(urllib.request.urlopen(req, timeout=20).read()).get("workflow_runs", [])
    except Exception as exc:
        return [finding("watch", "could not read workflow runs", error=repr(exc)[:120])], []
    slim = [{"name": r["name"], "status": r["status"], "conclusion": r["conclusion"], "at": r["created_at"]} for r in runs]
    bad = [r for r in slim if r["conclusion"] in ("failure", "timed_out", "startup_failure")]
    return ([finding("watch", f"{len(bad)} workflow run(s) failed in 2 days", runs=bad[:10])] if bad else []), slim[:20]


def run(ctx: dict | None = None) -> dict:
    found = board() + feeds() + models() + selftest()
    dk, space = disk()
    wf, runs = workflow_runs()
    found += dk + wf
    return {"status": status(found), "findings": found, "disk": space, "runs": runs,
            "summary": "all systems normal" if not found else f"{len(found)} issue(s)"}
