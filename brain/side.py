"""THE OTHER PICKS: what Nod says about a match beside its main pick, a handful of each, for the slips it suggests (public/js/surprise.js). Never the main picks: those are
on the card already. All of it comes from the same picture of the match as the predicted score, so nothing here speaks against it (every.answers)."""
from __future__ import annotations

import re

from . import every

KINDS = (("cards", r"booking|card"), ("corners", r"corner"), ("shots", r"shot|foul|offside"), ("half", r"half|quarter|period|set\b"), ("goals", r"goal|total|score|handicap|margin|point|games"))
EACH, MOST, LONGEST = 3, 14, 40


def flavour(i: str, q: dict) -> str:
    return "players" if i[0] == "p" else "score" if i == "s" else next((k for k, w in KINDS if re.search(w, f"{q.get('n', '')} {q['say']}", re.I)), "goals")


def pick(x: dict, r: dict) -> list[dict]:
    main = {str(r["market"]["id"]), *(str(c["market"][0]) for c in r.get("claims") or [] if c.get("market"))}; by = {}
    for i, q in every.everything(x):
        if i[0] == "b" or q.get("r") or q.get("gone") or not q.get("fair") or not 1.1 <= q["odds"] <= LONGEST or i[0] == "x" and q["key"][0] in main or not (i == "s" or .8 <= q["odds"] / q["fair"] <= 1.1):
            continue
        by.setdefault(flavour(i, q), []).append((q["odds"] / q["fair"], i, q))
    out = []
    for f, l in by.items():                                                          # the best paid of each kind
        out += [{"b": i, "f": f, "n": q.get("n") or "", "say": q.get("say") or "", "odds": q["odds"], "fair": q["fair"], **({"key": q["key"][2]} if i == "s" else {})} for _, i, q in sorted(l, key=lambda z: -z[0])[:EACH]]
    return out[:MOST + 4]
