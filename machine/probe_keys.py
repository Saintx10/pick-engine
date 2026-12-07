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
    anthropic()


def anthropic():
    """The Reader's key: one tiny call (no search), then one real Reader call on a
    match a few days out, so the model name, the web search tool and the cost are all
    checked. About two cents."""
    import json
    import urllib.error
    import urllib.request
    from . import reader as RD
    if not RD.ON:
        print("ANTHROPIC_API_KEY: not checked (the Reader is paused)")
        return
    if not RD.available():
        print("ANTHROPIC_API_KEY: missing")
        return
    body = {"model": RD.MODEL, "max_tokens": 5, "messages": [{"role": "user", "content": "Say ok."}]}
    req = urllib.request.Request(RD.API, data=json.dumps(body).encode(), method="POST", headers={
        "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            out = json.loads(r.read())
        print(f"ANTHROPIC_API_KEY: ok, model {out.get('model')}, usage {out.get('usage')}")
    except urllib.error.HTTPError as exc:
        print("ANTHROPIC_API_KEY: failed", exc.code, exc.read()[:300].decode(errors="replace"))
        return
    except Exception as exc:
        print("ANTHROPIC_API_KEY: failed", repr(exc)[:200])
        return
    for tool in ("web_search_20260209", "web_search_20250305"):    # which search tool answers, and why not
        body = {"model": RD.MODEL, "max_tokens": 300,
                "tools": [{"type": tool, "name": "web_search", "max_uses": 1}],
                "messages": [{"role": "user", "content": "Search the web once: who manages Arsenal today? One line."}]}
        req = urllib.request.Request(RD.API, data=json.dumps(body).encode(), method="POST", headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                out = json.loads(r.read())
            blocks = [(b.get("type"), (b.get("content") or {}).get("error_code") if isinstance(b.get("content"), dict) else
                       len(b.get("content") or []) if isinstance(b.get("content"), list) else None) for b in out["content"]]
            print(f"SEARCH {tool}: blocks {blocks}; stop {out.get('stop_reason')}; "
                  f"searches {(out.get('usage') or {}).get('server_tool_use')}; text "
                  f"{''.join(b.get('text', '') for b in out['content'] if b.get('type') == 'text')[:200]!r}")
        except urllib.error.HTTPError as exc:
            print(f"SEARCH {tool}: failed", exc.code, exc.read()[:300].decode(errors="replace"))
    try:
        facts, cost = RD._call(RD.ASK.format(home="Arsenal", away="Aston Villa", competition="Premier League",
                                             kickoff="next fixture"))
        print(f"READER: cost by the Reader's own prices ${cost:.4f}; facts {json.dumps(facts)[:600] if facts else None}")
    except urllib.error.HTTPError as exc:
        print("READER: failed", exc.code, exc.read()[:400].decode(errors="replace"))
    except Exception as exc:
        print("READER: failed", repr(exc)[:200])


if __name__ == "__main__":
    main()
