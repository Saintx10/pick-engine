"""The staged relevance funnel (one 100,000-run timeline, then the adversary
only on the few that deserve it).

Stage 1  every supported pre-match market in Tiers 1-2 is in play, priced or
         not, whatever its overround. Nothing is pruned; markets whose
         settlement rule is still unconfirmed are priced but not picked.
Stage 2  one simulation, every market priced at once as NumPy masks. Each
         market must clear its own bar: 60% plus a multiple-testing penalty
         that grows with how exotic it is (combos, exact scores, player
         markets...), plus 2 points if no bookmaker prices it and 3 if it is
         a corners/cards market without a bookmaker line to anchor it.
         Priced markets must also agree with the bookmakers (within 3 points).
         Price at least 1.40 (bookmaker price, or the Machine's own fair
         price when there is none).
Stage 3  the top 15 survivors face the hostile branches.
Stage 4  Relevant if one still clears its bar in its worst branch; the pick is
         the one with the most room above its bar.
"""
from __future__ import annotations

import copy
import math
import re

import numpy as np

from .adversary import branches
from .brain.memory import calibrate
from .simulate import simulate

N = 100_000
BASE_FLOOR = 0.60
MIN_ODDS = 1.40
AGREE = 0.03
SHORTLIST = 15
UNPRICED = 0.015
BASE_TOL = 0.05  # full-match slack; a half-match market gets half of it
FLOOR = 0.58
UNPROVEN = 0.01  # a market family with no pick memory yet must clear a higher bar
_CODE: dict[str, object] = {}


def _code(expr: str):
    c = _CODE.get(expr)
    if c is None:
        c = _CODE[expr] = compile(expr, "<rule>", "eval")
    return c


def price(F: dict, entries: list[dict]) -> dict:
    """{key: probability} for every entry; player rules expand per player."""
    env = {"__builtins__": {}}
    out = {}
    P = F.get("_players") or {}
    for e in entries:
        r = e["rule"]
        if r.get("player_slot"):
            for key, arr in P.items():
                side, name = key.split(":", 1)
                if side != r["player_slot"]:
                    continue
                w = np.asarray(eval(_code(r["win"]), env, {**F, **arr}), bool)
                out[f"{e['id']}@{name}"] = float(w.mean())
            continue
        w = np.asarray(eval(_code(r["win"]), env, F), bool)
        if "push" in r:
            pu = np.asarray(eval(_code(r["push"]), env, F), bool)
            out[e["id"]] = float((w & ~pu).mean() / max(1 - pu.mean(), 1e-9))
        else:
            out[e["id"]] = float(w.mean())
    return out


def _player_quote(quotes: dict, base_id: str, name: str):
    from .teams import norm
    kind = base_id.split("-home-player")[0].split("-away-player")[0]
    best = None
    for k, q in quotes.items():
        if k.startswith(f"player:{kind}:"):
            nm = k.split(":", 2)[2]
            a, b = norm(nm), norm(name)
            if a == b or a.split()[-1:] == b.split()[-1:] and a[:1] == b[:1]:
                best = q
    return best


def exposure(e: dict) -> float:
    """How much of the match a market depends on. A second-half market lives
    on about half the goals, so the same doubt about the teams moves it about
    half as much. Each market is judged against markets of its own exposure."""
    m = e["market"]
    x = 0.5 if re.search(r"(1st Half|2nd Half|1st H |2nd H |Half - )", m) else 1.0
    if re.search(r"(Home Team|Away Team|^Home |^Away |Home O/U|Away O/U|Clean Sheet|Win To Nil|to Win to Nil)", m) \
            and not re.search(r"(1X2|Or |Double)", m):
        x *= 0.65
    if "Early Goals" in m:
        x = 0.3
    if (e.get("rule") or {}).get("player_slot"):
        x = 0.5
    return x


def tolerance(e: dict, priced: bool, anchored: dict) -> float:
    """How many points the worst case may fall below its reference.
    Main markets get the most slack; every step more exotic (the multiple-
    testing penalty) takes slack away, and past zero the worst case has to
    BEAT the reference. No bookmaker price, or a corners/cards market without
    a bookmaker line, takes more."""
    t = BASE_TOL * exposure(e) - e.get("penalty", 0.0) - (0.0 if priced else UNPRICED)
    if e["tier"] == 2:
        t -= 0.01
        kind = "corners" if "orner" in e["market"] else "cards"
        if not anchored.get(kind, {}).get("anchored"):
            t -= 0.015
    return t


def run(market_exp, art, x: dict, key_share: dict, players: dict, entries: list[dict], quotes: dict,
        anchored: dict, n: int = N, seed: int = 11, force: tuple = ()) -> dict:
    by_id = {e["id"]: e for e in entries}
    e0 = copy.deepcopy(market_exp)
    br = branches(market_exp, art, x, key_share)
    for e in br.values():
        e.players = players
    for side in ("home", "away"):  # the XI perturbation: the key scorer really is out
        k = f"{side} key scorer out"
        if k in br and players.get(side):
            br[k].players = {**players, side: players[side][1:]}
    F = simulate(br["story"], n=n, seed=seed)
    lam = (br["story"].lam_h, br["story"].lam_a)
    cal_model = (art or {}).get("cal")
    raw = price(F, entries)
    # pick memory: what the Machine says, corrected by how its past calls in
    # this market family (and this kind of match) actually landed
    base, known = {}, {}
    for key, p in raw.items():
        base[key], known[key] = calibrate(p, by_id[key.partition("@")[0]]["market"], lam, cal_model)
    w_own = float((art or {}).get("w") or 0.0)
    agree = AGREE + 0.10 * w_own  # an earned own view may disagree with the market a little more
    cands = []
    for key, p in base.items():
        bid, _, who = key.partition("@")
        e = by_id[bid]
        if e.get("needs_confirmation"):
            continue
        q = _player_quote(quotes, bid, who) if who else quotes.get(bid)
        nv = None if who else (q or {}).get("novig")
        odds = (q or {}).get("median")
        priced = nv is not None
        fair = 1 / max(p, 1e-9)
        if (odds or fair) < MIN_ODDS:
            continue
        if priced and abs(p - nv) > agree:
            continue
        # reference: the bookmakers' no-vig chance, or the Machine's own clean
        # read when nobody prices it; the bar is that minus the market's slack
        # the more pessimistic of the two: no credit for the model merely
        # disagreeing with the bookmakers
        ref = min(nv, p) if priced else p
        b = max(FLOOR, ref - tolerance(e, priced, anchored) + (0.0 if known[key] else UNPROVEN))
        if p >= b:
            cands.append(((p - b) / exposure(e), key, b, odds, nv, priced))
    cands.sort(reverse=True)
    # shortlist across exposures (full match, halves, team, player...) so the
    # adversary tests every kind of market, not only the quietest
    short, per = [], {}
    for c in cands:
        ex = exposure(by_id[c[1].partition("@")[0]])
        if per.get(ex, 0) < 4:
            short.append(c); per[ex] = per.get(ex, 0) + 1
        if len(short) >= SHORTLIST:
            break
    for c in cands:  # a published pick being re-checked is always re-tested
        if c[1] in force and c not in short:
            short.append(c)
    worst = {c[1]: base[c[1]] for c in short}
    branch_of = {c[1]: "story" for c in short}
    need = [by_id[k.partition("@")[0]] for k in {c[1] for c in short}]
    need = list({e["id"]: e for e in need}.values())
    for name, e in br.items():
        if name == "story" or not short:
            continue
        P = price(simulate(e, n=n, seed=seed), need)
        for c in short:
            v = P.get(c[1], 0.0)
            v = calibrate(v, by_id[c[1].partition("@")[0]]["market"], lam, cal_model)[0]
            if v < worst[c[1]]:
                worst[c[1]], branch_of[c[1]] = v, name
    survivors, contenders = [], []
    for room, key, b, odds, nv, priced in short:
        w = worst[key]
        bid, _, who = key.partition("@")
        e = by_id[bid]
        sel = e["selection"]
        if who:
            sel = who if e["market"] != "Player Goals" else f"{who} {sel.split()[-1]}"
        row = ({"id": key, "market": e["market"], "selection": sel, "tier": e["tier"],
                          "complexity": e["complexity"], "p_base": round(base[key], 4), "p_worst": round(w, 4),
                          "p_said": round(raw[key], 4), "memory": known[key],
                          "bar": round(b, 3), "room": round((w - b) / exposure(e), 4),
                          "p_novig": None if nv is None else round(nv, 4),
                          "odds_seen": odds, "priced": priced, "branch": branch_of[key],
                          "min_odds": round(max(MIN_ODDS, odds * 0.97 if (odds and priced) else 1 / base[key]), 2)})
        contenders.append(row)
        if w >= b:
            survivors.append(row)
    survivors.sort(key=lambda c: -c["room"])
    contenders.sort(key=lambda c: -c["room"])
    best = survivors[0] if survivors else None
    return {"classification": "RELEVANT" if best else "IRRELEVANT", "pick": best, "survivors": survivors,
            "contender": contenders[0] if contenders else None, "F": F, "rows": {c["id"]: c for c in contenders},
            "forced_base": {k: base.get(k) for k in force},
            "branch_lams": [(e.lam_h, e.lam_a) for e in br.values()], "rho": br["story"].rho,
            "lam": lam, "considered": len(base), "shortlist": len(short),
            "base": base, "worst": worst}
