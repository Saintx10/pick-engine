"""Real bookmaker prices, free and keyless (19 Dec 2026: no paid APIs, no keys).

ESPN's public match summary carries two bookmakers for every league and cup the Machine watches:
  DraftKings  match result, one goals line, one handicap line (opening and latest price for each)
  Bet365      match result, double chance, one goals line
They are returned in API-Football's shape, so machine.market.parse_odds reads them unchanged. `opening()` gives
DraftKings' opening prices (THE FINCH uses them for closing line value).
"""
from __future__ import annotations

import json
import urllib.request

SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={eid}"


def decimal(v) -> float | None:
    """'+150' / '-120' (American), '13/5' (fractional) or 2.6 -> decimal odds."""
    try:
        s = str(v).strip()
        if "/" in s:
            a, b = s.split("/")
            return round(1 + float(a) / float(b), 3)
        x = float(s)
        if x >= 100:
            return round(1 + x / 100, 3)
        if x <= -100:
            return round(1 + 100 / -x, 3)
        return round(x, 3) if x > 1 else None
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def summary(slug: str, eid: str) -> dict:
    req = urllib.request.Request(SUMMARY.format(slug=slug, eid=eid), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read())


def _now(side: dict | None) -> dict:
    """The latest pre-match price: current, else close, else open."""
    side = side or {}
    return side.get("current") or side.get("close") or side.get("open") or {}


def _line(s) -> str | None:
    s = str(s or "").lstrip("ou")
    try:
        x = float(s)
    except ValueError:
        return None
    return f"{x:g}" if x != int(x) else str(int(x))


def _bet(name: str, values: list) -> dict | None:
    vals = [{"value": v, "odd": f"{o:.3f}"} for v, o in values if o and o > 1.0]
    return {"name": name, "values": vals} if len(vals) >= 2 else None


def draftkings(o: dict, when=_now) -> dict | None:
    ml, sp, tot = o.get("moneyline") or {}, o.get("pointSpread") or {}, o.get("total") or {}
    bets = [_bet("Match Winner", [(k.title(), decimal(when(ml.get(k)).get("odds"))) for k in ("home", "draw", "away")])]
    ov, un = when(tot.get("over")), when(tot.get("under"))
    if _line(ov.get("line")) and _line(ov.get("line")) == _line(un.get("line")):
        L = _line(ov.get("line"))
        bets.append(_bet("Goals Over/Under", [(f"Over {L}", decimal(ov.get("odds"))), (f"Under {L}", decimal(un.get("odds")))]))
    h, a = when(sp.get("home")), when(sp.get("away"))
    if h.get("line") and a.get("line"):
        bets.append(_bet("Asian Handicap", [(f"Home {h['line']}", decimal(h.get("odds"))), (f"Away {a['line']}", decimal(a.get("odds")))]))
    bets = [b for b in bets if b]
    return {"name": "DraftKings", "bets": bets} if bets else None


B365 = {"FullTimeResultHome": ("Match Winner", "Home"), "FullTimeResultDraw": ("Match Winner", "Draw"),
        "FullTimeResultAway": ("Match Winner", "Away"), "DoubleChanceHomeOrDraw": ("Double Chance", "Home/Draw"),
        "DoubleChanceHomeOrAway": ("Double Chance", "Home/Away"), "DoubleChanceDrawOrAway": ("Double Chance", "Draw/Away")}


def bet365(o: dict) -> dict | None:
    t = ((o.get("bettingOdds") or {}).get("teamOdds")) or {}
    pre = {k[len("preMatch"):]: v.get("value") for k, v in t.items() if k.startswith("preMatch")}
    by: dict[str, list] = {}
    for k, (bet, val) in B365.items():
        if k in pre:
            by.setdefault(bet, []).append((val, decimal(pre[k])))
    L = _line(pre.get("OverUnderHandicap"))
    if L:
        by["Goals Over/Under"] = [(f"Over {L}", decimal(pre.get("GoalLineOver"))), (f"Under {L}", decimal(pre.get("GoalLineUnder")))]
    bets = [b for b in (_bet(n, v) for n, v in by.items()) if b]
    return {"name": "Bet365", "bets": bets} if bets else None


def odds(slug: str, eid: str, doc: dict | None = None) -> list:
    """-> [{"bookmakers": [...]}] in API-Football's shape, or [] when ESPN carries no price."""
    try:
        doc = doc or summary(slug, eid)
    except Exception as exc:
        print(f"[espnodds] {slug} {eid}: {exc}")
        return []
    books = []
    for o in doc.get("odds") or []:
        name = (o.get("provider") or {}).get("name", "")
        if name == "DraftKings":
            books.append(draftkings(o))
        elif name == "Bet 365":
            books.append(bet365(o))
    books = [b for b in books if b]
    return [{"bookmakers": books}] if books else []


def opening(doc: dict) -> dict | None:
    """DraftKings' opening prices in the same shape (THE FINCH: closing line value)."""
    o = next((x for x in doc.get("odds") or [] if (x.get("provider") or {}).get("name") == "DraftKings"), None)
    return draftkings(o, when=lambda s: (s or {}).get("open") or {}) if o else None
