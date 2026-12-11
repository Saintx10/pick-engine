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
    if "shots on target" in m:
        return "Shots on Target"
    if "shot" in m:
        return "Shots"
    if "foul" in m:
        return "Fouls"
    if "offside" in m:
        return "Offsides"
    if "booking points" in m:
        return "Booking Points"
    if "corner" in m:
        return "Corners"
    if "booking" in m:
        return "Bookings"
    if "card" in m:
        return "Cards"
    return "Goals"


def _period(market: str) -> tuple[str, str]:
    """(prefix like '1st Half: ', the market without its half)"""
    for tag, word in (("BG - 1st Half - ", "1st Half"), ("BG - 2nd Half - ", "2nd Half"), ("1st Half - ", "1st Half"), ("2nd Half - ", "2nd Half"), ("HT ", "1st Half"), ("1st H ", "1st Half"), ("First Half ", "1st Half"), ("Second Half ", "2nd Half"),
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


def _margin(d: int, H: str, A: str, side: str) -> str | None:
    """A European handicap in plain words: home's margin (hg - ag) must beat, equal or fall short of d."""
    if side == "draw":
        if d == 0:
            return "Draw"
        return f"{H} to win by exactly {d}" if d > 0 else f"{A} to win by exactly {-d}"
    if side == "home":
        if d >= 0:
            return f"{H} to win by {d + 1} or more"
        return f"{H} to win or draw" if d == -1 else f"{H} not to lose by {-d} or more"
    if d <= 0:
        return f"{A} to win by {1 - d} or more"
    return f"{A} to win or draw" if d == 1 else f"{A} not to lose by {d} or more"


def _plain(market: str, sel: str, H: str, A: str) -> str | None:
    """Markets whose name alone says little, put the way a person would say the bet."""
    pre, m = _period(market)
    ml, sl = m.lower(), sel.lower()
    unit = _unit(market)
    who = lambda w: H if w.startswith("home") else A if w.startswith("away") else None
    # "X or Y" markets: No means neither comes in
    mm = re.match(r"(home team|away team|draw) or (over|under) x\.5", ml)
    if mm and sl.startswith("no"):
        line = re.search(r"\(([\d.]+)\)", sel).group(1)
        res = "No draw" if mm.group(1) == "draw" else f"{who(mm.group(1))} not to win"
        return f"{pre}{res} and {'Under' if mm.group(2) == 'over' else 'Over'} {line} Goals"
    mm = re.match(r"(home team|away team|draw) or gg/ng", ml)
    if mm and sl.startswith("no"):
        res = "No draw" if mm.group(1) == "draw" else f"{who(mm.group(1))} not to win"
        return f"{pre}{res} and {'Not Both Teams to Score' if 'GG' in sel else 'Both Teams to Score'}"
    mm = re.match(r"(home|away|draw) or any clean sheet", ml)
    if mm and sl.startswith("no"):
        res = "No draw" if mm.group(1) == "draw" else f"{who(mm.group(1))} not to win"
        return f"{pre}{res} and Both Teams to Score"
    if ml == "no draw both teams to score y/n" and sl == "no":
        return "A draw, or Not Both Teams to Score"
    # European handicap 1:0, 0:1 ...
    mm = re.match(r"handicap( x:y)?$", ml)
    if mm:
        h = re.match(r"(Home|Away|Draw)\s*\((\d+):(\d+)\)", sel)
        if h:
            txt = _margin(int(h.group(3)) - int(h.group(2)), H, A, h.group(1).lower())
            return f"{pre}{txt} (handicap {h.group(2)}:{h.group(3)})" if txt else None
        h = re.match(r"(Home|Away)\s*\(([+-]?[\d.]+)\)", sel)
        if h and float(h.group(2)) != 0:
            v = h.group(2) if h.group(2)[0] in "+-" else "+" + h.group(2)
            return f"{pre}Handicap: {_side(h.group(1), H, A)} {v} Goals"
    # "1UP": paid as a win once the side goes a goal up
    if ml in ("1x2 - 1up", "1x2 - 2up", "double chance - 1up"):
        n = "2" if "2up" in ml else "1"
        up = f"{n} goal{'s' if n == '2' else ''} up"
        bits = [x.strip().lower() for x in re.split(r" or ", sel)]
        sides = [b for b in bits if b != "draw"]
        if not sides:
            return "Draw"
        if len(sides) == 2:
            return f"{H} or {A} to win or go {up} (no draw)"
        t = _side(sides[0], H, A)
        return f"{t} to win, draw or go {up}" if "draw" in bits else f"{t} to win or go {up}"
    # the team that has more of something
    mm = re.match(r"(booking points|booking|bookings|corner|corners|shots on target|shots|fouls|offsides) 1x2$", ml)
    if mm:
        if sl == "draw":
            return f"{pre}Same number of {unit}"
        return f"{pre}{_side(sel, H, A)} more {unit}"
    # what comes first or last
    mm = re.match(r"(next goal|xth goal|last goal|xth booking|xth corner)$", ml)
    if mm:
        thing = {"next goal": "score first", "xth goal": "score first", "last goal": "score last",
                 "xth booking": "get the first Booking", "xth corner": "get the first Corner"}[mm.group(1)]
        if sl in ("none", "no goal"):
            return f"{pre}No {'Bookings' if 'booking' in ml else 'Corners' if 'corner' in ml else 'Goals'}"
        return f"{pre}{_side(sel, H, A)} to {thing}"
    mm = re.match(r"xth goal scored \((\d+) min\)", ml)
    if mm:
        if sl in ("none", "no goal"):
            return "No goals"
        a, b = sel.split("-")
        return f"First goal between minute {a} and {b}"
    # over/under on shots, fouls, offsides, booking points, and totals named "Total ..."
    mm = re.match(r"(home|away)?( team)?\s*(total )?(shots on target|shots|fouls|offsides|booking points|bookings|corners)( total)?( over/under| o/u)?$", ml)
    if mm and re.match(r"(over|under)\s", sl):
        side = f"{who(mm.group(1))} " if mm.group(1) else ""
        return f"{pre}{side}{_ou(sel, unit)}"
    mm = re.match(r"team (1st|2nd) half (shots on target|shots)", ml)
    if mm:
        t = re.match(r"(Home|Away)\s+(.+)", sel)
        if t:
            return f"{mm.group(1)} Half: {_side(t.group(1), H, A)} {_range(t.group(2), unit)}"
    # exact counts and ranges, with the half kept
    mm = re.match(r"(home|away)?( team)?\s*(exact corners|corner range|exact bookings)$", ml)
    if mm:
        side = f"{who(mm.group(1))}: " if mm.group(1) else ""
        return f"{pre}{side}{_range(sel, 'Corners' if 'corner' in ml else 'Bookings')}"
    mm = re.match(r"match cards( 1st half| 2nd half)?$", ml)
    if mm:
        half = mm.group(1).strip().replace("half", "Half") + ": " if mm.group(1) else pre
        return f"{half}{_range(sel, 'Cards')}"
    if "multigoals" in ml and sl.startswith("no goal") and not ml.startswith(("home", "away")):
        return f"{pre}No goals"
    if ml.startswith("goal bounds") and re.fullmatch(r"\d+-\d+\+", sel):
        w = {"goal bounds - home": f"{H}: ", "goal bounds - away": f"{A}: ", "goal bounds - 1st half": "1st Half: "}.get(ml, pre)
        return f"{w}{sel.split('-')[0]} or more Goals"
    if ml.startswith("excluded goals") and sel.endswith("+"):
        w = {"excluded goals - home": f"{H}: ", "excluded goals - away": f"{A}: ", "excluded goals - 1st half": "1st Half: "}.get(ml, pre)
        n = int(sel[:-1]) - 1
        return f"{w}{n} Goal{'' if n == 1 else 's'} or fewer"
    if "correct score" in ml and sl == "other":
        return f"{pre}Correct score: any score not listed"
    mm = re.match(r"(home |away )?(team )?(total )?odd/even( corners| goals)?$", ml.replace("total odd", "odd"))
    if "odd/even" in ml and sl in ("odd", "even"):
        side = f"{who(ml)}: " if ml.startswith(("home", "away")) else ""
        return f"{pre}{side}{sel.lower() if side else sel.title()} number of {unit}"
    # who leads, runs of goals, comebacks
    mm = re.match(r"(any team|home team|away team) to lead by (\d+) goals?", ml)
    if mm:
        t = "Either side" if mm.group(1) == "any team" else who(mm.group(1))
        n = mm.group(2)
        g = "Goal" if n == "1" else "Goals"
        if sl == "yes":
            return f"{t} to lead by {n} {g} at some point"
        return f"{'Neither side' if t == 'Either side' else t} {'to ' if t == 'Either side' else 'never to '}lead by {n} {g}".replace("Neither side to lead", "Neither side ever to lead")
    mm = re.match(r"(any team|home team|away team) to score (\d+) or more goals in a row", ml)
    if mm:
        t = "Either side" if mm.group(1) == "any team" else who(mm.group(1))
        if sl == "yes":
            return f"{t} to score {mm.group(2)} or more Goals in a row"
        return f"{'Neither side' if t == 'Either side' else t + ' not'} to score {mm.group(2)} or more Goals in a row"
    mm = re.match(r"(home|away) team to win from behind", ml)
    if mm:
        return f"{who(mm.group(1))} to win from behind" if sl == "yes" else f"{who(mm.group(1))} not to win from behind"
    if ml == "player not to score":
        p = re.match(r"(Home|Away) Player \((.+)\)", sel)
        if p:
            return f"{p.group(2)} ({_side(p.group(1), H, A)}) not to score"
    # early goals: Over k.5 means k goals by a set minute (machine/catalog/tiers.py)
    if ml == "over/under - early goals":
        e = re.match(r"(Over|Under) (\d)\.5", sel)
        mins = {1: 10, 2: 30, 3: 50}.get(int(e.group(2))) if e else None
        if mins:
            k = int(e.group(2))
            g = "Goal" if k == 1 else "Goals"
            return f"{k} or more {g} by minute {mins}" if e.group(1) == "Over" else f"Fewer than {k} {g} by minute {mins}"
    mm = re.match(r"both halves (over|under) x?\.?5?", ml)
    if mm and sl.startswith("no"):
        line = re.search(r"([\d.]+)", sel)
        x = float(line.group(1)) if line else 0.5
        if mm.group(1) == "over":
            n = int(x)
            return "At least one half with no goals" if n == 0 else f"At least one half with {n} Goal{'' if n == 1 else 's'} or fewer"
        n = int(x) + 1
        return f"At least one half with {n} or more Goals"
    mm = re.match(r"winning margin", ml)
    if mm:
        w = re.match(r"(Home|Away) by (\d+)(\+?)", sel)
        if w:
            n = w.group(2)
            more = " or more Goals" if w.group(3) else (" Goal exactly" if n == "1" else " Goals exactly")
            return f"{_side(w.group(1), H, A)} to win by {n}{more}"
    return None


def _line(market: str, selection: str, home: str = "Home", away: str = "Away") -> str:
    plain = _plain(market, selection.strip(), home, away)
    if plain:
        return plain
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
            try:
                zero = float(h) == 0
            except ValueError:
                zero = False
            if zero and mm.group(1) != "Draw":   # a level handicap is Draw No Bet: say so
                return f"{pre}{_side(mm.group(1), H, A)} to win (Draw No Bet)"
            return f"{pre}{_side(mm.group(1), H, A)} {h} Goals"
    if "corner handicap" in ml or "bookings handicap" in ml:
        mm = re.match(r"(Home|Away)\s*\(?([+-][\d.]+)\)?", sel)
        if mm:
            what = "Corner" if "corner" in ml else "Booking"
            return f"{pre}{what} handicap: {_side(mm.group(1), H, A)} {mm.group(2)}"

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
