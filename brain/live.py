"""LIVE: the brain watches a match being played, and speaks up when what it sees isn't in the price.

The score says who is ahead; the running commentary says who is playing. Every shot is written there with its minute and where it was taken from, every corner, every red card.
The reader (store/live/reader.json) is a formula learned from 273,856 moments of old matches: what was expected before kickoff, the minute, the score, and how both sides have been
playing until now -> how many more goals each of them will score. It was tried on 164,928 moments it had never seen: where it expected more than the score and the old price did,
things happened as often as it said, in every kind of bet it may offer.

  watch   once a minute, for as long as matches are on (.github/workflows/live.yml): the commentary from ESPN, the prices and the site's own chances from Football.com
  speak   only if the reader sees clearly more than the score does, the price still pays at least what is fair, and both are true two looks in a row. One pick from a match,
          a few a day. It stays open while the price is good; a goal or a falling price closes it
  tell    the branch `live` holds one file, live.json, always the newest. The alarm on Cloudflare carries it into the app and sends the alerts (people/live.js)

How each pick ended, what was seen and what the site thought at that moment are kept (store/live), so that the reader can be judged against live prices, which nobody gives away.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np

from . import every
from . import markets as K
from .collect import ROOT, STORE

TZ, HOLD = ZoneInfo("Africa/Lagos"), STORE / "live"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
R = json.loads((HOLD / "reader.json").read_text())
A_DAY, APART = 6, 8                                                                   # picks a day, and minutes between two
LONGEST = 5.4 * 3600                                                                  # a run on GitHub may last six hours


def get(url: str, tries: int = 2) -> dict | None:
    for k in range(tries):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130 Mobile Safari/537.36", "Accept": "application/json"}), timeout=15).read())
        except Exception:
            time.sleep(1 + k)
    return None


# ------------------------------------------------------------------ what was seen
PLACE = [("pen", r"penalty"), ("very", r"very close range"), ("six", r"six yard box"), ("centre", r"centre of the box"), ("side", r"(left|right) side of the box"), ("angle", r"difficult angle"), ("far", r"more than \d+ yards|long range"), ("out", r"outside the box")]
WORTH = ("six", "centre", "side", "angle", "far", "out", "pen", "very")


def worth(s: str) -> float:
    """How often a shot like this one goes in"""
    w = next((n for n, r in PLACE if re.search(r, s)), "out")
    if w == "pen":
        return .78
    x = [w == q for q in WORTH] + ["header" in s, "through ball" in s, "fast break" in s, "set piece" in s or "following a corner" in s, "header" in s and w in ("very", "six")]
    return float(1 / (1 + np.exp(-(R["xg"]["b"] + np.dot(R["xg"]["coef"], x)))))


def listen(said: list[dict], home: str, away: str) -> list[tuple] | None:
    """The commentary -> (minute, what, whose, how good a chance). None: it can't be told who is who"""
    rows, names, half = [], {}, 1
    for k in said:
        s, v = k.get("text") or "", (k.get("time") or {}).get("value")
        if s.startswith("Second Half begins"):
            half = 2
        if v is None:
            continue
        t = min(v / 60, 45) if half == 1 else max(45, min(v / 60, 90))
        corner = re.match(r"Corner,\s+(.+?)\. Conceded", s)
        what = "G" if s.startswith("Goal!") else "O" if s.startswith("Own Goal") else "C" if corner else "S" if re.match(r"(Attempt (missed|saved|blocked)|Penalty (missed|saved))[.!]", s) or "hits the" in s else "R" if re.search(r"red card|second yellow", s, re.I) else None
        if what:
            who = corner[1] if corner else (re.findall(r"\(([^()]+)\)", s) or [None])[0] if what != "O" else next((n for n in (home, away) if n in s.split(".")[0]), None)
            rows.append((round(t, 1), what, who, s))
            if who and what in "GSC":
                names[who] = names.get(who, 0) + 1
    two = sorted(names, key=names.get, reverse=True)[:2]
    near = lambda a, b: len(set(a.lower().split()) & set(b.lower().split())) + 2 * (a == b)
    side = {}
    for n in two:
        side[n] = "h" if near(n, home) > near(n, away) else "a" if near(n, away) > near(n, home) else None
    if len(two) == 2 and None in side.values():
        x = next((n for n in two if side[n]), None)
        if not x:
            return None
        side[next(n for n in two if n != x)] = "a" if side[x] == "h" else "h"
    side |= {home: "h", away: "a"}
    out = [(t, w, side.get(n), worth(s) if w in "GS" else 0.) for t, w, n, s in rows]
    return [(t, w, {"h": "a", "a": "h"}.get(s) if w == "O" else s, g) for t, w, s, g in out if s]


def state(seen: list[tuple], t: float) -> dict:
    """Both sides until now: goals, good chances in all and lately, shots, corners, red cards"""
    out = {}
    for s in "ha":
        q = [z for z in seen if z[2] == s and z[0] < t + 1]; sh = [(u, g) for u, w, _, g in q if w in "GS"]; free = [(u, g) for u, g in sh if g != .78]
        out[s] = {"goals": sum(w in "GO" for _, w, _, _ in q), "xg": sum(g for _, g in free), "xg15": sum(g for u, g in free if u > t - 15), "shots": len(sh), "shots15": sum(u > t - 15 for u, _ in sh),
                  "corners": sum(w == "C" for _, w, _, _ in q), "corners15": sum(w == "C" and u > t - 15 for u, w, _, _ in q), "reds": sum(w == "R" for _, w, _, _ in q)}
    return out


# ------------------------------------------------------------------ what it means
def more(x: dict, t: float, lam: tuple) -> dict:
    """{side: (goals still to come as the reader sees it, as the score alone would have it)}"""
    out = {}
    for me, op, home, lm, lo in (("h", "a", 1, *lam), ("a", "h", 0, lam[1], lam[0])):
        m, o = x[me], x[op]; e, left, d = t / 95, (95 - t) / 95, m["goals"] - o["goals"]; c = float(np.clip(d, -3, 3)); q = np.sqrt
        z = np.array([np.log(lm), np.log(lo), np.log(left), left, home, c, c * e, abs(c), (d == 0) * e, (d < 0) * e, (d > 0) * e, m["reds"], o["reds"], m["reds"] * left, o["reds"] * left,
                      np.log((m["xg"] + .5) / (lm * e + .5)), np.log((o["xg"] + .5) / (lo * e + .5)), np.log((m["xg"] + .5) / (lm * e + .5)) * e, np.log((o["xg"] + .5) / (lo * e + .5)) * e, m["xg15"], o["xg15"],
                      q(m["shots"]) - q(12 * e), q(o["shots"]) - q(12 * e), (q(m["shots"]) - q(12 * e)) * e, m["shots15"], o["shots15"], m["corners15"], o["corners15"], q(m["corners"]) - q(5 * e), q(o["corners"]) - q(5 * e)], float)
        z = (z - np.array(R["mu"])) / np.array(R["sd"]); k = len(R["w0"])
        out[me] = (float(np.exp(R["b"] + z @ np.array(R["w"]))), float(np.exp(R["b0"] + z[:k] @ np.array(R["w0"]))))
    return out


GOALS = np.arange(11)
LOGF = np.cumsum(np.log(np.maximum(GOALS, 1)))
poisson = lambda l: np.exp(-l + GOALS * np.log(max(l, 1e-9)) - LOGF)


def expected(o1: float, ox: float, o2: float, over: float | None) -> tuple:
    """The goals the price before kickoff expected of each side. Chances in, not prices"""
    best = (9, 1.4, 1.1)
    for step, span in ((.2, 14), (.04, 6), (.01, 5)):
        _, a0, b0 = best
        for a in a0 + step * np.arange(-span, span + 1):
            for b in b0 + step * np.arange(-span, span + 1):
                if a > .15 and b > .15:
                    P = np.outer(poisson(a), poisson(b)); h, d = np.tril(P, -1).sum(), np.trace(P); e = (h - o1) ** 2 + (d - ox) ** 2 + (1 - h - d - o2) ** 2
                    if over:
                        e += (P[np.add.outer(GOALS, GOALS) > 2].sum() - over) ** 2
                    if e < best[0]:
                        best = (e, a, b)
    return float(best[1]), float(best[2])


READS = {1: "x", 10: "x", 11: "dnb", 18: "ou", 19: "h", 20: "a", 29: "btts"}              # who wins, two of the three, goals in all, of one side, both score


def chance(key: tuple, rest: dict, now: tuple, which: int) -> float | None:
    """How likely a bet is, from the goals still to come. which: 0 the reader, 1 the score alone"""
    h, a = rest["h"][which], rest["a"][which]
    try:
        i, s = int(key[0]), K.spec(key[1])
        if i == 8:                                                                    # the next goal
            if int(s["goalnr"]) != sum(now) + 1:
                return None
            some = 1 - np.exp(-(h + a)); w = key[2].lower(); return float(some * h / (h + a) if w == "home" else some * a / (h + a) if w == "away" else 1 - some)
        P = np.outer(poisson(h), poisson(a)).ravel(); H, A = (z.ravel() for z in np.meshgrid(GOALS + now[0], GOALS + now[1], indexing="ij")); w = every.R[READS[i]](key[2], s, H, A); w, v = w if isinstance(w, tuple) else (w, np.zeros_like(P))
        return float((P * w).sum() / max(1e-6, 1 - (P * v).sum()))
    except (KeyError, ValueError, AttributeError, IndexError):
        return None


def mix(p: float, q: float, w: float = .5) -> float:
    """The reader and the site, half each until their own record says otherwise: the site reads matches too"""
    l = lambda x: np.log(x / (1 - x)); return float(1 / (1 + np.exp(-(w * l(np.clip(p, .01, .99)) + (1 - w) * l(np.clip(q, .01, .99))))))


def choose(sale: dict, rest: dict, now: tuple) -> dict | None:
    """The best thing to say about a match at this moment, if there is one"""
    best = None
    for k, (price, site) in sale.items():
        if not 1.4 <= price <= 4 or not .05 < site < .95 or (p := chance(k, rest, now, 0)) is None or (p0 := chance(k, rest, now, 1)) is None:
            continue
        ours = mix(p, site)
        if p >= 1.07 * p0 and p >= 1.05 * site and price * ours >= 1.0 and (best is None or price * ours > best["pays"]):      # seen in the match, not in the price, and worth it
            best = {"key": list(k), "odds": price, "fair": round(1 / ours, 2), "pays": price * ours, "saw": round(p, 3), "site": round(site, 3)}
    return best


def told(key: list, home: str, away: str) -> str:
    k, s = int(key[0]), K.spec(key[1]); w = key[2].replace("Home", home).replace("Away", away)
    return {1: "Draw at the end" if key[2] == "Draw" else f"{w} to win", 10: w, 11: f"{w} to win, draw no bet", 18: f"{w} goals", 19: f"{home} {key[2].lower()} goals", 20: f"{away} {key[2].lower()} goals", 29: "Both teams to score" if key[2] == "Yes" else "Not both to score",
            8: "No more goals" if key[2] == "None" else f"{w} to score next"}[k] if k != 8 or s else w


def why(x: dict, seen: list[tuple], t: int, key: list, home: str, away: str) -> str:
    """What was seen, in one or two sentences. Only things that were counted"""
    n = {"h": home, "a": away}; l = lambda k: max("ha", key=lambda s: x[s][k]); s = l("xg15") if max(x["h"]["xg15"], x["a"]["xg15"]) > .25 else l("xg"); o = "a" if s == "h" else "h"; m, v = x[s], x[o]; few = key[2].startswith("Under") or key[2] in ("None", "No", "Draw")
    score = f"{x['h']['goals']}-{x['a']['goals']}"
    if few and x["h"]["xg15"] + x["a"]["xg15"] < .2:
        return f"Nobody is getting through. {x['h']['shots15'] + x['a']['shots15'] or 'No'} shots between them in the last 15 minutes, hardly a good one."
    last = 0
    for u, w, z, _ in sorted(seen, reverse=True):
        if w in "GS":
            if z != s:
                break
            last += 1
    a = f"{n[s]} had the last {last} shots." if last >= 4 else f"{n[s]} had {m['shots15']} shots to {v['shots15']} in the last 15 minutes." if m["shots15"] >= 3 and m["shots15"] > v["shots15"] else f"{n[s]} lead the shots {m['shots']} to {v['shots']}." if m["shots"] > v["shots"] else f"{n[s]} have had the better chances."
    b = f" {x[o]['reds'] and n[o] + ' are a man down.' or ''}" if v["reds"] else f" {m['corners15']} corners in that time." if m["corners15"] >= 3 else ""
    c = f" Still {score}." if m["goals"] <= v["goals"] else ""
    return (a + b + c).replace("  ", " ")


# ------------------------------------------------------------------ one match, one look
def look(r: dict, game: dict) -> dict | None:
    """r: {id, slug, home, away, site_id, lam}. game: how the site has it now (minute, score)"""
    d = get(f"{ESPN}/{r['slug']}/summary?event={r['id']}")
    try:
        c = d["header"]["competitions"][0]; st = c["status"]; n = {q["homeAway"][0]: q for q in c["competitors"]}
    except (TypeError, KeyError, IndexError):
        return None
    kind, goals = st["type"]["state"], tuple(int(n[s].get("score") or 0) for s in "ha"); said = d.get("commentary") or []
    seen = listen(sorted(said, key=lambda k: int(k.get("sequence") or 0)), n["h"]["team"]["displayName"], n["a"]["team"]["displayName"])
    clock = re.match(r"(\d+)", st.get("displayClock") or ""); t = float(clock[1]) if clock else 0.; half = int(st.get("period") or 0)
    t = 45. if "HALFTIME" in st["type"]["name"] else min(t, 45.) if half == 1 else min(t, 90.)
    return {"state": kind, "done": bool(st["type"].get("completed")), "off": bool(re.search("POSTPONED|CANCELED|ABANDONED|SUSPENDED", st["type"]["name"])), "t": t, "goals": goals, "seen": seen, "x": state(seen, t) if seen else None, "talk": len(said), "name": st["type"]["name"]}


def site_now() -> dict:
    """Every football match being played, as the site has it: {its number: (minute, score)}"""
    out, d = {}, get(f"{K.SITES['Football.com']}/liveOrPrematchEvents?sportId=sr%3Asport%3A1")
    for x in ((d or {}).get("data") or []):
        for e in x.get("events") or []:
            if e.get("setScore") and (e.get("playedSeconds") or e.get("matchStatus") == "HT"):
                out[e["eventId"]] = (int(str(e.get("playedSeconds") or "45:00").split(":")[0]), tuple(int(z) for z in e["setScore"].split(":")))
    return out


def on_sale(site_id: str) -> dict:
    d = (get(f"{K.SITES['Football.com']}/event?eventId={site_id.replace(':', '%3A')}&productId=1") or {}).get("data") or {}
    return {(str(m["id"]), m.get("specifier") or "", o["desc"].replace(d["homeTeamName"], "Home").replace(d["awayTeamName"], "Away")): (float(o["odds"]), float(o.get("probability") or 0))
            for m in d.get("markets") or [] if str(m.get("status", "0")) == "0" and int(m["id"]) in (*READS, 8) for o in m.get("outcomes") or [] if str(o.get("isActive")) == "1"}


# ------------------------------------------------------------------ the day's picks
def ended(p: dict, x: dict) -> str | None:
    """won, lost or void, as soon as it can't change any more"""
    if x["off"]:
        return "void"
    (h, a), now, key = x["goals"], tuple(p["score"]), tuple(p["key"]); over = x["done"]
    if key[0] == "8":
        new = [z for z in x["seen"] or [] if z[1] in "GO"][sum(now):]
        return None if not new and not over else ("won" if key[2] == "None" else "lost") if not new else "won" if new[0][2] == {"Home": "h", "Away": "a"}.get(key[2]) else "lost"
    w = every.R[READS[int(key[0])]](key[2], K.spec(key[1]), np.array([h]), np.array([a])); w, v = w if isinstance(w, tuple) else (w, np.zeros(1))
    if over:
        return "void" if v[0] else "won" if w[0] else "lost"
    if int(key[0]) in (18, 19, 20, 29) and not v[0]:                                  # goals only go up: an over that is in stays in
        up = key[2].startswith("Over") or key[2] == "Yes"
        return "won" if up and w[0] else "lost" if not up and not w[0] else None
    return None


def step(doc: dict, games: list[dict], live: dict, now: datetime, log: list) -> None:
    """One look at everything. doc: {"on": [...], "picks": [...]}, what the app is given"""
    on, mine = [], {p["id"]: p for p in doc["picks"]}
    playing = [r for r in games if r["site_id"] in live or mine.get(r["id"], {}).get("result", 1) is None]
    with ThreadPoolExecutor(6) as ex:
        looks = list(ex.map(lambda r: look(r, live.get(r["site_id"])), playing))
    for r, x in zip(playing, looks):
        if not x:
            continue
        p, t = mine.get(r["id"]), x["t"]
        if p and p["result"] is None:
            p["at"], p["goals"] = int(t), list(x["goals"])
            if res := ended(p, x):
                p |= {"result": res, "open": False, "final": "-".join(map(str, x["goals"])) if x["done"] else None}
        if p and x["done"] and not p.get("final"):
            p["final"] = "-".join(map(str, x["goals"]))
        if x["state"] != "in" or not x["x"] or x["talk"] < 8:
            continue
        rest, s = more(x["x"], max(t, 5), r["lam"]), live.get(r["site_id"]); agree = bool(s) and s[1] == x["goals"] and x["goals"] == (x["x"]["h"]["goals"], x["x"]["a"]["goals"])
        pulse = [[round(sum(g for u, w, z, g in x["seen"] if w in "GS" and z == side and q * 5 <= u < q * 5 + 5 + (q == 17) * 9), 2) for q in range(18)] for side in "ha"]
        on.append({"id": r["id"], "t": int(t), "ht": "HALFTIME" in x["name"], "goals": list(x["goals"]), "pulse": pulse, "shots": [x["x"][z]["shots"] for z in "ha"], "corners": [x["x"][z]["corners"] for z in "ha"], "reds": [x["x"][z]["reds"] for z in "ha"],
                   "next": [round(rest[z][0], 2) for z in "ha"], "was": [round(rest[z][1], 2) for z in "ha"]})
        fresh = [u for u, w, _, _ in x["seen"] if w in "GOR"]; quiet = not fresh or t - max(fresh) >= 2
        clear = max(abs(np.log(rest[z][0] / rest[z][1])) for z in "ha") > .07
        if not agree or not 15 <= t <= 82 or not (clear or p):
            r["twice"] = None; continue
        sale = on_sale(r["site_id"])
        if sale and int(t) % 5 == 0:
            log.append({"id": r["id"], "t": t, "goals": x["goals"], "rest": [round(v, 3) for z in "ha" for v in rest[z]], "sale": [[*k, *v] for k, v in sale.items() if k[0] in ("1", "18", "8")]})
        if p:
            if p["result"] is None:
                price = sale.get(tuple(p["key"]), (0, 0))[0]; p["now"] = price or p.get("now")
                if p["open"] and (not price or price < p["take"] or x["goals"] != tuple(p["score"]) or t - p["min"] > 12):
                    p["open"] = False
            continue
        best = choose(sale, rest, x["goals"]) if quiet else None; was, r["twice"] = r.get("twice"), best and tuple(best["key"])
        last = max([datetime.fromisoformat(q["made"]) for q in doc["picks"]], default=None)
        if best and was == tuple(best["key"]) and len(doc["picks"]) < A_DAY and (not last or now - last > timedelta(minutes=APART)):
            doc["picks"].append({"id": r["id"], "match": f"{r['home']} v {r['away']}", "min": int(t), "score": list(x["goals"]), "key": best["key"], "say": told(best["key"], r["home"], r["away"]), "odds": best["odds"], "take": max(1.3, min(best["fair"], best["odds"])), "saw": best["saw"], "site": best["site"],
                                 "why": why(x["x"], x["seen"], int(t), best["key"], r["home"], r["away"]), "open": True, "now": best["odds"], "made": now.isoformat(timespec="seconds"), "result": None, "final": None, "goals": list(x["goals"]), "at": int(t)})
    seen = {z["id"] for z in on}
    for p in doc["picks"]:
        if p["open"] and p["id"] not in seen:
            p["open"] = False
    doc["on"], doc["at"] = sorted(on, key=lambda z: -max(abs(np.log(a / b)) for a, b in zip(z["next"], z["was"]))), now.isoformat(timespec="seconds")


def today(now: datetime) -> list[dict]:
    """The football on Nod's card that is being played or about to, with what was expected of it before kickoff"""
    import gzip
    out = []
    for d in {(now - timedelta(hours=3)).date().isoformat(), now.date().isoformat()}:
        p, o = STORE / "picks" / f"{d}.json", STORE / "offers" / f"{d}.json.gz"
        offers = json.loads(gzip.decompress(o.read_bytes())) if o.exists() else {}
        for r in json.loads(p.read_text())["picks"] if p.exists() else []:
            ko = datetime.fromisoformat(r["kickoff"]); q = {tuple(z[:3]): z[4] for z in (offers.get(r["id"]) or {}).get("m") or []}; w = [q.get(("1", "", k)) for k in ("Home", "Draw", "Away")]
            if r.get("site_id") and all(w) and -150 < (ko - now).total_seconds() / 60 < 330:
                two = (r.get("site_path") or "").split("/")[-2:-1]; h, a = (two[0].replace("_", " ").split(" vs ") + [""])[:2] if two and " vs " in two[0].replace("_", " ") else (r["home"], r["away"])
                out.append({"id": r["id"], "slug": r["slug"], "home": h or r["home"], "away": a or r["away"], "site_id": r["site_id"], "ko": ko, "lam": expected(*w, q.get(("18", "total=2.5", "Over 2.5")))})
    return out


# ------------------------------------------------------------------ giving it away: one file on a branch of its own, always only the newest
def give(doc: dict) -> None:
    f = ROOT / ".live"; f.mkdir(exist_ok=True); (f / "live.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"))); run = lambda *a: subprocess.run(["git", "-C", str(f), *a], check=True, capture_output=True, timeout=60)
    if not (f / ".git").exists():
        run("init", "-q", "-b", "live"); run("config", "user.name", "the-brain"); run("config", "user.email", "the-brain@users.noreply.github.com")
        run("remote", "add", "origin", f"https://x-access-token:{os.environ['GITHUB_TOKEN']}@github.com/{os.environ['GITHUB_REPOSITORY']}.git")
    run("add", "live.json"); run("commit", "-q", "--allow-empty", "-m", "Live", *(["--amend"] if subprocess.run(["git", "-C", str(f), "rev-parse", "HEAD"], capture_output=True).returncode == 0 else [])); run("push", "-qf", "origin", "live")


def read(day: str) -> dict:
    p = HOLD / f"{day}.json"
    return json.loads(p.read_text()) if p.exists() else {"day": day, "picks": [], "on": []}


def record(day: str) -> list[dict]:
    """How the live picks of earlier days ended, newest first: counted, nothing else"""
    return [{"day": p.stem, "say": z["say"], "odds": z["odds"], "result": z["result"]} for p in sorted(HOLD.glob("20*.json"), reverse=True)[:60] if p.stem < day for z in json.loads(p.read_text())["picks"] if z["result"]]


def main() -> None:
    begun = time.time(); now = datetime.now(TZ); day = (now - timedelta(hours=3)).date().isoformat(); games = today(now); doc, log = read(day), []; doc["before"] = record(day)
    held = get(f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', 'Saintx10/pick-engine')}/live/live.json?{int(time.time())}")
    if held and held.get("day") == day:                                                # a run before this one was cut short
        doc["picks"] = held["picks"]
    print(len(games), "matches to watch"); fails = 0
    while games and time.time() - begun < LONGEST:
        t0, now = time.time(), datetime.now(TZ); games = [r for r in games if (now - r["ko"]).total_seconds() < 150 * 60 or any(p["id"] == r["id"] and p["result"] is None for p in doc["picks"]) and (now - r["ko"]).total_seconds() < 240 * 60]
        near = [r for r in games if (now - r["ko"]).total_seconds() > -20 * 60]
        if not near:                                                                  # nothing for a while: the alarm starts it again in time
            break
        try:
            step(doc, [r for r in near if now >= r["ko"]], site_now(), now, log); give(doc); fails = 0
        except Exception as e:
            fails += 1; print("trouble:", type(e).__name__, str(e)[:200])
            if fails > 15:
                raise
        time.sleep(max(5, 60 - (time.time() - t0)))
    doc["on"] = []; (HOLD / f"{day}.json").write_text(json.dumps({"day": day, "picks": doc["picks"]}, indent=1, ensure_ascii=False))
    try:
        give(doc)
    except Exception as e:
        print("trouble:", str(e)[:200])
    if log:
        import gzip
        with gzip.open(HOLD / f"looks-{day}.jsonl.gz", "at") as f:
            f.writelines(json.dumps(z, separators=(",", ":")) + "\n" for z in log)
    print(len(doc["picks"]), "picks;", len(log), "looks kept")


if __name__ == "__main__":
    main()
