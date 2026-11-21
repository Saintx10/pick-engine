"""Check which API-Football endpoints the current plan allows (prints only
status and counts, never the key)."""
from datetime import date

from .apifootball import ApiFootball

api = ApiFootball(day=date.today().isoformat())
print("requests used before probe:", api.used, "/", api.budget)
for ep, params in [("fixtures/players", {"fixture": 1575222}), ("fixtures/events", {"fixture": 1575222})]:
    try:
        r = api.get(ep, **params)
        print(f"OK   {ep} -> {len(r)} items")
        if ep == "fixtures/players" and r:
            p = r[0]["players"][0]
            s = p["statistics"][0]
            print("   sample:", p["player"]["name"], "| keys:", list(s.keys()))
            print("   games:", s.get("games"), "| goals:", s.get("goals"), "| shots:", s.get("shots"), "| penalty:", s.get("penalty"))
    except Exception as exc:
        print(f"FAIL {ep} -> {exc}")
print("requests used after probe:", api.used)
