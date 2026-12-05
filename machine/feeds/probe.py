"""Check the outside feeds from GitHub (where they can be reached): keys, coaches, referees, injuries."""
import json
import os
import urllib.request

from ..ingestors.http import get


def main():
    from .. import probe_keys
    probe_keys.main()
    k = os.environ.get("FOOTBALL_DATA_ORG_KEY")
    if k:
        h = {"X-Auth-Token": k}
        for path in ("/competitions/PL/teams", "/matches?dateFrom=2026-12-05&dateTo=2026-12-06"):
            try:
                body, _ = get("https://api.football-data.org/v4" + path, headers=h)
                if "teams" in body:
                    t = body["teams"][0]
                    print(path, len(body["teams"]), "teams; first:", t.get("name"), "coach:", json.dumps(t.get("coach"))[:200])
                else:
                    ms = body.get("matches", [])
                    print(path, len(ms), "matches;", sum(1 for m in ms if m.get("referees")), "with referees;",
                          json.dumps((ms[0] if ms else {}).get("referees"))[:200], sorted({m["competition"]["code"] for m in ms}))
            except Exception as e:
                print(path, "failed", repr(e)[:200])
    try:
        req = urllib.request.Request("https://fantasy.premierleague.com/api/bootstrap-static/", headers={"User-Agent": "Mozilla/5.0"})
        b = json.loads(urllib.request.urlopen(req, timeout=30).read())
        out = [e for e in b["elements"] if e["status"] != "a"]
        print("FPL:", len(b["elements"]), "players,", len(out), "not fully available; e.g.", [(e["web_name"], e["status"], e["news"][:40]) for e in out[:3]])
    except Exception as e:
        print("FPL failed", repr(e)[:200])


if __name__ == "__main__":
    main()


def referees():
    from ..daily import load_dossiers
    from ..ingestors import football_data_org
    from ..teams import match
    ds = load_dossiers("2026-12-05")
    fdo = football_data_org.matches("2026-12-05", "2026-12-06")
    print("fdo returned", None if fdo is None else len(fdo), (fdo or [None])[0])
    hit = 0
    for d in ds:
        for m in fdo or []:
            if m.get("referee") and m["kickoff"][:10] == d["kickoff"][:10] and match(d["home"]["name"], [m["home"]]) \
                    and match(d["away"]["name"], [m["away"]]):
                hit += 1
                break
    print("dossiers", len(ds), "matched with a referee", hit)


if __name__ == "__main__":
    referees()
