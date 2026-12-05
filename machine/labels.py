"""Every call in one plain line, as Admin reads a ticket.

    label(market, selection, home, away)    "Chelsea or Over 2.5 Goals", "Over 9.5 Corners",
                                            "Arsenal to win and Both Teams to Score"
    allowed(market, selection)              False for what the Machine never offers:
                                            booking points, goalscorer markets, the "No" side of
                                            OR markets, and any OR-with-goals call off the 2.5 line
                                            ("Home or Under 2.5 Goals" yes, "Draw or Under 1.5 Goals" no).
                                            "Home or Over 2.5 Goals" wins if Home win OR the match
                                            has 3+ goals

Every Over/Under says what it counts (Goals, Corners, Bookings, Cards) and which half
when it is a half.
"""
from __future__ import annotations

import re


def allowed(market: str, selection: str) -> bool:
    m = market.lower()
    if "booking points" in m or "goalscorer" in m:
        return False
    if re.search(r"\bor\b", m) and "double chance" not in m and "res or match res" not in m \
            and selection.strip().lower().startswith("no"):
        return False
    if re.search(r"\bor (over|under)\b", m) and "(2.5)" not in selection:
        return False                              # Admin, 5 Dec: an OR call with goals is always on the 2.5 line
    return True


def _unit(market: str) -> str:
    m = market.lower()
    if "corner" in m:
        return "Corners"
    if "booking" in m:
        return "Bookings"
    if "card" in m:
        return "Cards"
    return "Goals"


def _period(market: str) -> tuple[str, str]:
    """(prefix like '1st Half: ', the market without its half)"""
    for tag, word in (("BG - 1st Half - ", "1st Half"), ("BG - 2nd Half - ", "2nd Half"), ("1st Half - ", "1st Half"), ("2nd Half - ", "2nd Half"), ("HT ", "1st Half"),
                      ("2nd Half ", "2nd Half"), ("1st Half ", "1st Half")):
        if market.startswith(tag):
            return f"{word}: ", market[len(tag):]
    return "", market


def _side(word: str, H: str, A: str) -> str:
    w = word.strip()
    return {"home": H, "away": A, "draw": "Draw"}.get(w.lower(), w)


def _result(word: str, H: str, A: str) -> str:
    w = word.strip().lower()
    return {"home": f"{H} to win", "away": f"{A} to win", "draw": "Draw"}.get(w, word)


def _dc(pair: str, H: str, A: str) -> str:
    a, b = [x.strip() for x in re.split(r"/| or ", pair, maxsplit=1)]
    if {a.lower(), b.lower()} == {"home", "away"}:
        return f"{H} or {A} (no draw)"
    return f"{_side(a, H, A)} or {_side(b, H, A)}"


def _ou(sel: str, unit: str) -> str:
    m = re.match(r"(Over|Under)\s+([\d.]+)", sel.strip(), re.I)
    return f"{m.group(1).title()} {m.group(2)} {unit}" if m else sel


def _gg(word: str) -> str:
    return "Both Teams to Score" if word.strip().lower() in ("yes", "gg") else "Not Both Teams to Score"


def _range(sel: str, what: str) -> str:
    s = sel.strip()
    if s.endswith("+"):
        return f"{s[:-1]} or more {what}"
    if "-" in s:
        a, b = s.split("-", 1)
        return f"{a} to {b} {what}"
    return f"Exactly {s} {what[:-1] if s == '1' else what}"


def label(market: str, selection: str, home: str = "Home", away: str = "Away") -> str | None:
    """The one-line name, for OR calls only (Admin, 6 Dec: every other call keeps its original name)."""
    m = market.lower()
    if not re.search(r"\bor\b", m) or "double chance" in m or "res or match res" in m:
        return None
    return _line(market, selection, home, away)


def _line(market: str, selection: str, home: str = "Home", away: str = "Away") -> str:
    H, A, sel = home, away, selection.strip()
    pre, m = _period(market)
    ml = m.lower()
    unit = _unit(market)
    goals = "Goals"                       # the half is already in front: "1st Half: Over 1.5 Goals"

    # --- OR markets: the one line, either half wins
    mm = re.match(r"(Home Team|Away Team|Draw) Or (Over|Under) X\.5", m, re.I)
    if mm:
        line = re.search(r"\(([\d.]+)\)", sel).group(1)
        who = {"home team": H, "away team": A, "draw": "Draw"}[mm.group(1).lower()]
        return f"{pre}{who} or {mm.group(2).title()} {line} Goals"
    mm = re.match(r"(Home Team|Away Team|Draw) Or GG/NG", m, re.I)
    if mm:
        who = {"home team": H, "away team": A, "draw": "Draw"}[mm.group(1).lower()]
        return f"{pre}{who} or {_gg('yes' if 'GG' in sel else 'no')}"
    mm = re.match(r"(Home|Away|Draw) Or Any Clean Sheet", m, re.I)
    if mm:
        return f"{pre}{_side(mm.group(1), H, A)} or a Clean Sheet (either side)"
    if "res or match res" in ml:
        return f"{_side(sel, H, A)} leading at half-time or winning at full-time" if sel.lower() != "draw" \
            else "Draw at half-time or at full-time"

    # --- results
    if ml in ("1x2", "result"):
        return f"{pre}{_result(sel, H, A)}"
    if ml == "double chance":
        return f"{pre}{_dc(sel, H, A)}"
    if ml == "draw no bet":
        return f"{pre}{_side(sel, H, A)} to win (Draw No Bet)"
    if ml in ("home no bet", "away no bet"):
        who = H if ml.startswith("home") else A
        return f"{pre}{_result(sel, H, A)} (money back if {who} win)"
    if ml == "winning margin":
        mm = re.match(r"(Home|Away) by (.+)", sel)
        return f"{_side(mm.group(1), H, A)} to win by {mm.group(2)}" if mm else sel
    if ml.startswith("1x2 - ") and "up" in ml:
        return f"{market}: {sel}"

    # --- both teams to score and clean sheets
    if ml == "gg/ng":
        return f"{pre}{_gg(sel)}"
    if ml == "gg/ng 2+":
        return "Both Teams to Score 2+ each" if sel.lower() == "yes" else "Not Both Teams to Score 2+ each"
    if ml.startswith("gg in both halves"):
        return "Both Teams to Score in both halves" if sel.lower() == "yes" else "Not Both Teams to Score in both halves"
    if ml == "1st/2nd half gg/ng":
        a, b = sel.split("/")
        return f"1st Half: {_gg(a)}; 2nd Half: {_gg(b)}"
    if "no draw both teams to score" in ml:
        return "No draw and Both Teams to Score" if sel.lower() == "yes" else "Not (no draw and Both Teams to Score)"
    if ml == "which team to score":
        return {"none": "No goals", "only home": f"Only {H} to score", "only away": f"Only {A} to score",
                "both teams": "Both Teams to Score"}.get(sel.lower(), sel)
    mm = re.match(r"(home|away)( team)? clean sheet", ml)
    if mm:
        who, other = (H, A) if mm.group(1) == "home" else (A, H)
        return f"{pre}{who} to keep a Clean Sheet" if sel.lower() == "yes" else f"{pre}{other} to score"
    mm = re.match(r"(home|away)( team)? (to )?win to nil", ml)
    if mm:
        who = H if mm.group(1) == "home" else A
        return f"{pre}{who} to win to nil" if sel.lower() == "yes" else f"{pre}{who} not to win to nil"

    # --- goal counts
    if ml in ("over/under", "total") or ml.startswith("over/under") and "&" not in ml:
        return f"{pre}{_ou(sel, goals if pre else 'Goals')}"
    mm = re.match(r"(home|away)( team)?( o/u| total| team total)", ml)
    if mm and "booking" not in ml and "corner" not in ml:
        return f"{pre}{H if mm.group(1) == 'home' else A} {_ou(sel, 'Goals')}"
    if ml in ("exact goals",):
        return f"{pre}{_range(sel, 'Goals')}"
    mm = re.match(r"(home|away) team exact goals", ml)
    if mm:
        return f"{H if mm.group(1) == 'home' else A}: {_range(sel, 'Goals')}"
    if ml in ("multigoals", "goal range") or ml.startswith("goal bounds"):
        who = {"goal bounds - home": f"{H}: ", "goal bounds - away": f"{A}: ", "goal bounds - 1st half": "1st Half: "}.get(ml, "")
        return f"{pre}{who}{_range(sel, 'Goals')}"
    mm = re.match(r"(home|away) team multigoals", ml)
    if mm:
        who = H if mm.group(1) == "home" else A
        return f"{who} not to score" if sel.lower().startswith("no goal") else f"{who}: {_range(sel, 'Goals')}"
    if ml.startswith("excluded goals"):
        who = {"excluded goals - home": f"{H}: ", "excluded goals - away": f"{A}: ",
               "excluded goals - 1st half": "1st Half: "}.get(ml, "")
        return f"{who}Not {_range(sel, 'Goals').replace('Exactly ', 'exactly ')}"
    if ml.startswith("both halves over") or ml.startswith("both halves under"):
        line = re.search(r"([\d.]+)", sel or m)
        word = "Over" if "over" in ml else "Under"
        ln = line.group(1) if line else "0.5"
        return f"{word} {ln} Goals in each half" if not sel.lower().startswith("no") else f"Not {word} {ln} Goals in each half"
    if "highest scoring half" in ml:
        who = H if ml.startswith("home") else A if ml.startswith("away") else None
        tail = {"1st half": "1st Half", "2nd half": "2nd Half"}.get(sel.lower(), sel)
        if sel.lower() == "equal":
            return f"{who} score the same in both halves" if who else "Same number of Goals in both halves"
        return f"{who} score more in the {tail}" if who else f"Most Goals in the {tail}"

    # --- halves and spells
    mm = re.match(r"(home|away) to (score in both halves|win both halves|win either half)", ml)
    if mm:
        who = H if mm.group(1) == "home" else A
        return f"{who} to {mm.group(2)}" if sel.lower() == "yes" else f"{who} not to {mm.group(2)}"
    if ml in ("halftime/fulltime",):
        a, b = sel.split("/")
        return f"Half-time {_side(a, H, A)}, full-time {_side(b, H, A)}"

    # --- combinations ("&" means both must come in)
    if "&" in sel:
        parts = [p.strip() for p in sel.split("&")]
        out = []
        for k, p in enumerate(parts):
            pl = p.lower()
            if re.match(r"(over|under)\s", pl):
                half = "1st Half " if "1st half total" in ml and not pre else ""
                out.append(_ou(p, f"{half}Goals".strip()))
            elif pl in ("yes", "no"):
                scope = " in the 1st Half" if "1st half both" in ml else " in the 2nd Half" if "2nd half both" in ml else ""
                out.append(_gg(pl) + scope)
            elif "/" in p and k == 0 and ("double chance" in ml or ml.startswith("dc") or " dc" in ml):
                out.append(_dc(p, H, A))
            elif "/" in p and k == 0:
                a, b = p.split("/")
                out.append(f"Half-time {_side(a, H, A)}, full-time {_side(b, H, A)}")
            elif re.fullmatch(r"\d\+?", p):
                out.append(_range(p, "Goals"))
            else:
                out.append(_result(p, H, A))
        joint = ", and " if " or " in out[0] else " and "
        return f"{pre}" + joint.join(out)

    # --- scores
    if "correct score" in ml or ml.startswith("bg - "):
        if " " in sel and ":" in sel:
            a, b = sel.split(" ")
            return f"Half-time {H} {a.replace(':', '-')} {A}, full-time {b.replace(':', '-')}"
        return f"{pre}Correct score {H} {sel.replace(':', '-')} {A}"
    if ml == "multiscores":
        return f"Correct score {H} v {A}: {sel.replace(':', '-')}"

    # --- handicaps
    if "handicap" in ml and "corner" not in ml and "booking" not in ml:
        mm = re.match(r"(Home|Away|Draw)\s*\(([^)]+)\)", sel)
        if mm:
            h = mm.group(2)
            if ":" in h:
                return f"{pre}Handicap {h}: {_side(mm.group(1), H, A)}"
            return f"{pre}{_side(mm.group(1), H, A)} {h} Goals"
    if "corner handicap" in ml or "bookings handicap" in ml:
        mm = re.match(r"(Home|Away)\s*\(?([+-][\d.]+)\)?", sel)
        if mm:
            return f"{_side(mm.group(1), H, A)} {mm.group(2)} {unit}"

    # --- corners, bookings, cards
    if ml in ("corners 1x2", "bookings 1x2"):
        return f"{_side(sel, H, A)} more {unit}" if sel.lower() != "draw" else f"Same number of {unit}"
    if ml in ("corners - over/under", "bookings - over/under"):
        return _ou(sel, unit)
    mm = re.match(r"(home|away) team total (corners|bookings)", ml)
    if mm:
        return f"{H if mm.group(1) == 'home' else A} {_ou(sel, unit)}"
    if "corner range" in ml:
        who = f"{H}: " if ml.startswith("home") else f"{A}: " if ml.startswith("away") else ""
        return f"{who}{_range(sel, 'Corners')}"
    if "exact bookings" in ml:
        who = f"{H}: " if ml.startswith("home") else f"{A}: " if ml.startswith("away") else ""
        return f"{who}{_range(sel, 'Bookings')}"
    if ml == "match cards":
        return _range(sel, "Cards")
    if "sending off" in ml:
        who = f"{H} " if ml.startswith("home") else f"{A} " if ml.startswith("away") else ""
        return f"A red card for {who.strip() or 'either side'}" if sel.lower() == "yes" else f"No red card for {who.strip() or 'either side'}"

    # anything else: the market and the selection with the clubs' names, and the unit on any line
    s = re.sub(r"\b(Over|Under)\s+([\d.]+)\b(?!\s+(Goals|Corners|Bookings|Cards))", lambda x: f"{x.group(1)} {x.group(2)} {unit}", sel)
    mk = market.replace("Home Team", H).replace("Away Team", A)
    return f"{mk}: {_side(s, H, A) if s.lower() in ('home', 'away') else s}"
