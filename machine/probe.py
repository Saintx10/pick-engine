"""Check which API-Football endpoints the current plan allows (prints only
status and counts, never the key)."""
from datetime import date

from .apifootball import ApiFootball

api = ApiFootball(day=date.today().isoformat())
print("requests used before probe:", api.used, "/", api.budget)
for ep, params in [("players/squads", {"team": 40}), ("coachs", {"team": 40})]:
    try:
        r = api.get(ep, **params)
        print(f"OK   {ep} -> {len(r)} items")
        if ep == "players/squads" and r:
            ps = r[0]["players"]
            print("   players:", len(ps), "| sample:", [(p["name"], p["position"], p.get("number")) for p in ps[:4]])
        if ep == "coachs" and r:
            cur = [c for c in r if any(j.get("end") is None and j["team"]["id"] == 40 for j in c.get("career", []))]
            print("   current coach:", [c["name"] for c in cur])
    except Exception as exc:
        print(f"FAIL {ep} -> {exc}")
print("requests used after probe:", api.used)
