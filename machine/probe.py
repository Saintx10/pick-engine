"""Check which API-Football endpoints the current plan allows (prints only
status and counts, never the key)."""
import json
from datetime import date

from .apifootball import ApiFootball

api = ApiFootball(day=date.today().isoformat())
print("requests used before probe:", api.used, "/", api.budget)
fx = api.get("fixtures", date=date.today().isoformat(), timezone="Africa/Lagos")
epl = [f for f in fx if f["league"]["id"] == 39] or fx
f = epl[0]
fid, tid = f["fixture"]["id"], f["teams"]["home"]["id"]
print("fixtures by date:", len(fx), "| sample:", f["teams"]["home"]["name"], "v", f["teams"]["away"]["name"], f["league"]["season"])
tests = [("odds", {"fixture": fid}), ("injuries", {"fixture": fid}),
         ("fixtures", {"team": tid, "last": 5}), ("fixtures/lineups", {"fixture": fid}),
         ("fixtures", {"ids": str(fid)}), ("fixtures/headtohead", {"h2h": f"{tid}-{f['teams']['away']['id']}", "last": 3})]
for ep, params in tests:
    try:
        r = api.get(ep, **params)
        extra = ""
        if ep == "odds" and r:
            extra = f"bookmakers={len(r[0].get('bookmakers', []))} bets={len(r[0]['bookmakers'][0]['bets']) if r[0].get('bookmakers') else 0}"
        print(f"OK   {ep} {list(params)} -> {len(r)} items {extra}")
    except Exception as exc:
        print(f"FAIL {ep} {list(params)} -> {exc}")
print("requests used after probe:", api.used)
