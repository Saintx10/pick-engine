"""Last night's One Fifty and Six stay until their own matches are over, each at its own time. Needs tests/people.sh running. python tests/changeover.py"""
import copy, json
from datetime import datetime, timedelta, timezone
from playwright.sync_api import sync_playwright

B, NOW = json.load(open("public/board.json")), datetime.now(timezone(timedelta(hours=1))); FOOT = [p for p in B["picks"] if p["sport"] == "football" and p.get("claims")][:3]


def board(over):
    """three matches of last night; `over`: which of them have ended. The first is One Fifty, all three are The Six"""
    b, old = copy.deepcopy(B), []
    for i, p in enumerate(FOOT):
        q = {**copy.deepcopy(p), "id": f"9{i}", "kickoff": (NOW - timedelta(minutes=60)).strftime("%Y-%m-%dT%H:%M+01:00"), "result": None, "final": None}
        if i in over: q["final"] = "2-1"; [k.update(result="won") for k in q["claims"]]
        old.append(q)
    z = lambda q: {k: q["claims"][-1][k] for k in ("bet", "odds", "say")} | {"id": q["id"]}; b["picks"] = old + b["picks"]; b["before"] = {"day": "-", "six": [z(q) for q in old], "fifty": {"odds": 1.55, "legs": [z(old[0])]}}; return b


with sync_playwright() as pw:
    chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    for over, fifty, six in (((), True, True), ((0,), False, True), ((0, 1, 2), False, False)):
        c = chrome.new_context(viewport={"width": 390, "height": 844}, service_workers="block", timezone_id="Africa/Lagos"); b = board(over); c.route("**/board.json", lambda r: r.fulfill(json=b)); c.route("https://**", lambda r: r.abort()); c.add_init_script("localStorage.setItem('nod.guided','1');localStorage.setItem('nod.year','\"off\"');localStorage.setItem('nod.news','99')")
        g = c.new_page(); g.goto("http://localhost:8799/#/today"); g.wait_for_selector(".hero"); t = g.inner_text("main"); assert ("Last night" in g.inner_text(".hero")) == fifty, (over, g.inner_text(".hero")); assert ("The new six come" in t) == six, (over, t[:900]); c.close()
print("changeover: nothing leaves before its own matches are over")
