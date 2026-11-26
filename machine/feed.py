"""Small public feeds for the app (no engine internals)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def public(doc: dict) -> dict:
    """Finch's minimal output. The app receives the number (the pick and the
    lowest price worth taking) plus the Machine's predictions. No reasons, no
    scores, no evidence, no weights: the workings stay inside the Machine."""
    out = []
    for f in doc.get("fixtures", []):
        p = f.get("pick") or {}
        pr = f.get("prediction") or {}
        out.append({k: f.get(k) for k in ("fixture_id", "kickoff", "corner", "competition", "round", "home", "away",
                                          "home_logo", "away_logo", "pick_of_the_day", "final_score")}
                   | {"pick": {"market": p.get("market"), "selection": p.get("selection"),
                               "min_odds": p.get("min_odds"), "result": p.get("result")} if p else None,
                      "prediction": {"score": (pr.get("scores") or [{}])[0].get("score"),
                                     "scorers": {s: [x["name"] for x in (pr.get("scorers") or {}).get(s, [])[:2]]
                                                 for s in ("home", "away")}}})
    acca = doc.get("accumulator")
    core = {}
    try:
        lock = json.loads((ROOT / "data" / "state" / "core.lock").read_text())
        core = {"version": doc.get("brain_version", 0), "sealed_at": lock.get("sealed_at")}
    except Exception:
        pass
    return {"date": doc.get("date"), "generated_at": doc.get("generated_at"), "core": core, "fixtures": out,
            "accumulator": {"legs": acca["legs"], "min_odds": acca.get("min_odds")} if acca else None}


def write_public(doc: dict):
    (ROOT / "app" / "latest.json").write_text(json.dumps(public(doc), indent=1, default=float))


def build_history(picks_dir: Path | None = None, out: Path | None = None, days: int = 45) -> dict:
    """Day-by-day results for the Record tab: picks won, Pick of the Day."""
    picks_dir = picks_dir or ROOT / "data" / "picks"
    out = out or ROOT / "app" / "history.json"
    rows = []
    for path in sorted(picks_dir.glob("20*.json"), reverse=True)[:days]:
        doc = json.loads(path.read_text())
        fx = [f for f in doc.get("fixtures", []) if f.get("verdict") == "PICK" and f.get("corner", "main") == "main"]
        settled = [f for f in fx if f["pick"].get("result") in ("win", "lose")]
        potd = next((f for f in fx if f.get("pick_of_the_day")), None)
        rows.append({"date": doc["date"], "picks": len(fx), "settled": len(settled),
                     "wins": sum(1 for f in settled if f["pick"]["result"] == "win"),
                     "potd": {"match": f"{potd['home']} v {potd['away']}",
                              "selection": f"{potd['pick']['market']}: {potd['pick']['selection']}",
                              "result": potd["pick"].get("result")} if potd else None})
    feed = {"days": rows}
    out.write_text(json.dumps(feed, indent=1))
    return feed


if __name__ == "__main__":
    print(json.dumps(build_history(), indent=1)[:600])
