"""Check that each API key works, without spending quota or printing keys."""
import os

from .ingestors.http import get


def main():
    k = os.environ.get("ODDS_API_KEY")
    if not k:
        print("ODDS_API_KEY: missing")
    else:
        try:
            body, hdr = get(f"https://api.the-odds-api.com/v4/sports?apiKey={k}")  # free endpoint, 0 credits
            soc = [s["key"] for s in body if s["key"].startswith("soccer_")]
            print(f"ODDS_API_KEY: ok, {len(soc)} football competitions, credits left {hdr.get('x-requests-remaining') or hdr.get('X-Requests-Remaining')}")
        except Exception as exc:
            print("ODDS_API_KEY: failed", exc)
    k = os.environ.get("FOOTBALL_DATA_ORG_KEY")
    if not k:
        print("FOOTBALL_DATA_ORG_KEY: missing")
    else:
        try:
            body, _ = get("https://api.football-data.org/v4/matches", headers={"X-Auth-Token": k})
            ms = body.get("matches", [])
            refs = sum(1 for m in ms if m.get("referees"))
            print(f"FOOTBALL_DATA_ORG_KEY: ok, {len(ms)} matches today, {refs} with referees")
        except Exception as exc:
            print("FOOTBALL_DATA_ORG_KEY: failed", exc)


if __name__ == "__main__":
    main()
