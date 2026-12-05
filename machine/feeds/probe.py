"""Print the shape of ESPN's data so the feeds can be written against it (run on GitHub)."""
import json
import urllib.request

E = "https://site.api.espn.com/apis/site/v2/sports/soccer"


def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
        return json.loads(r.read())


def keys(x, depth=0, maxd=3, pre=""):
    if depth > maxd:
        return
    if isinstance(x, dict):
        for k, v in list(x.items())[:40]:
            print("  " * depth + pre + k, type(v).__name__, (str(v)[:80] if not isinstance(v, (dict, list)) else ""))
            keys(v, depth + 1, maxd)
    elif isinstance(x, list) and x:
        keys(x[0], depth, maxd, pre="[0].")


sb = get(f"{E}/uefa.champions/scoreboard?dates=20261125")
ev = sb["events"][0]
print("=== scoreboard event"); keys(ev, maxd=4)
sm = get(f"{E}/uefa.champions/summary?event={ev['id']}")
print("=== summary top", list(sm.keys()))
print("=== boxscore"); keys(sm.get("boxscore", {}), maxd=4)
print("=== gameInfo"); keys(sm.get("gameInfo", {}), maxd=3)
print("=== header.competitions[0]"); keys(sm.get("header", {}).get("competitions", [{}])[0], maxd=3)
tid = ev["competitions"][0]["competitors"][0]["team"]["id"]
for u in (f"{E}/eng.1/teams/{tid}", f"{E}/uefa.champions/teams/{tid}/roster"):
    try:
        t = get(u)
        print("===", u.split("soccer/")[1], list(t.keys()))
        for k in ("coach", "coaches"):
            if k in t:
                print(k, json.dumps(t[k])[:300])
        if "team" in t:
            print("team keys", list(t["team"].keys()))
            for k in ("coach", "coaches", "staff"):
                if k in t["team"]:
                    print(k, json.dumps(t["team"][k])[:300])
    except Exception as e:
        print(u, repr(e))
for lg, d in (("eng.1", "20261129"), ("esp.1", "20261129")):
    s = get(f"{E}/{lg}/scoreboard?dates={d}")["events"][0]
    sm = get(f"{E}/{lg}/summary?event={s['id']}")
    print("===", lg, "officials", json.dumps(sm.get("gameInfo", {}).get("officials"))[:300])
    print("injuries key", "injuries" in sm, json.dumps(sm.get("injuries"))[:300])
    print("rosters coach", [json.dumps((r.get("coach") or r.get("team", {}).get("coach")))[:120] for r in sm.get("rosters", [])])
