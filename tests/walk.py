"""Opens the real app in a real browser and walks through it, the easy days and the awkward ones. python tests/walk.py [folder for pictures]"""
import copy, json, sys, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT, SHOTS = Path(__file__).resolve().parents[1], Path(sys.argv[1]) if len(sys.argv) > 1 else None
BOARD = json.loads((ROOT / "tests" / "board.sample.json").read_text())
DAY = BOARD["day"]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


def results(b):
    f = b["features"].get("fifty")
    by = {p["id"]: p for p in b["picks"]}
    return {"days": [{"day": b["day"], "picks": [{k: p.get(k) for k in ("id", "home", "away", "league", "odds", "final", "result")} | {"say": p["pick"]} for p in b["picks"]],
                      "six": [x["id"] for x in b["features"].get("six", [])],
                      "fifty": f and {**f, "legs": [{**x, **{k: by[x["id"]][k] for k in ("home", "away", "final")}} for x in f["legs"]], "result": "won"}}] if b["picks"] else []}


def played(b):
    b = copy.deepcopy(b)
    for i, p in enumerate(b["picks"]):
        p["final"], p["result"] = "2-1", ("won", "won", "lost", "won", "void")[i % 5]
        for c in p.get("claims") or []: c["result"] = "won"
    return b


def awkward(b):
    b = copy.deepcopy(b); s = b["features"]["six"]; b["features"]["six"] = s[:4]
    b["features"]["fifty"] = {"legs": s[:2], "odds": 1.77}
    p = next(p for p in b["picks"] if p["id"] == s[0]["id"]); p["late"] = {"at": f"{DAY}T15:15+01:00", "stands": False, "now_says": "under 3.5 goals"}
    p["home"] = "Borussia Mönchengladbach"; p["away"] = "Wolverhampton Wanderers"
    return b


def quiet_day(b):
    return {**b, "picks": [], "features": {"six": [], "fifty": None}}


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=ROOT / "public")); threading.Thread(target=srv.serve_forever, daemon=True).start()
    url, bad = f"http://localhost:{srv.server_port}/", []
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)

        def phone(board, at="14:45", size=(390, 844), **k):
            c = chrome.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id="Africa/Lagos", permissions=["clipboard-read", "clipboard-write"], **{"service_workers": "block", **k})
            c.add_init_script(f"const D=Date,skew=D.parse('{DAY}T{at}+01:00')-D.now();Date=class extends D{{constructor(...a){{a.length?super(...a):super(D.now()+skew)}}static now(){{return D.now()+skew}}}};delete Navigator.prototype.share;")
            if board:
                c.route("**/board.json", lambda r: r.fulfill(json=board)); c.route("**/results.json", lambda r: r.fulfill(json=results(board)))
                c.route("**/claims/*.json", lambda r: r.fulfill(json={p["id"]: {"claims": {x["bet"]: "won" for x in p.get("claims") or []}} for p in board["picks"] if p["result"]}))
            g = c.new_page(); g.on("pageerror", lambda e: bad.append(str(e))); g.on("console", lambda m: m.type == "error" and "ERR_" not in m.text and bad.append(m.text))
            g.goto(url); g.wait_for_selector("#main section")
            return g

        def snap(g, name):
            assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{name} spills sideways"
            assert "%" not in g.inner_text("body") and "undefined" not in g.inner_text("body") and "null" not in g.inner_text("body"), name
            if SHOTS: g.screenshot(path=str(SHOTS / f"{name}.png"))

        for name, board, at in (("day", BOARD, "14:45"), ("night", played(BOARD), "23:30"), ("awkward", awkward(BOARD), "14:45"), ("empty", quiet_day(BOARD), "09:00")):
            for size in ((390, 844), (320, 568), (1280, 800)):
                g = phone(board, at, size); w = f"{name}-{size[0]}"
                snap(g, w)
                for tab in ("Tailor", "Full Card", "Results"):
                    g.click(f"nav >> text={tab}"); g.wait_for_timeout(60); snap(g, f"{w}-{tab.replace(' ', '')}")
                if board["picks"]:
                    g.click("nav >> text=Full Card"); g.click(".pick >> nth=9"); g.wait_for_selector("dialog[open]"); snap(g, f"{w}-match")
                    g.keyboard.press("Escape"); g.wait_for_timeout(120); assert g.url.endswith("#/card"), g.url
                    g.click(".pick >> nth=9"); g.go_back(); g.wait_for_timeout(120); assert not g.query_selector("dialog[open]"), "back closes the match"
                g.context.close()

        # Tailor from start to finish: ask, swap, remove, stake, keep, share, and a friend opening the link
        g = phone(BOARD); g.click("text=What slip do you want?"); g.fill("#ask", "8 odds, no corners"); g.keyboard.press("Enter"); g.wait_for_selector(".sum")
        assert "no corners" in g.inner_text(".heard") and 7 < float(g.inner_text(".sum span >> nth=1")) < 9.5
        n = g.locator("[data-drop]").count(); g.click("[data-swap='0']"); g.click("[data-drop='0']"); assert g.locator("[data-drop]").count() == n - 1
        g.fill("#stake", "500"); total = float(g.inner_text(".sum span >> nth=1")); back = int(g.inner_text(".stake output").strip("₦").replace(",", "")); assert abs(back - 500 * total) <= 3, (back, total)
        g.click("[data-keep]"); assert g.locator(".kept").count() == 1; g.click("[data-share]"); g.wait_for_timeout(150); text = g.evaluate("navigator.clipboard.readText()"); assert "Nod slip" in text, text
        link = text.split("\n")[-1]; f = phone(BOARD); f.goto(link); f.reload(); f.wait_for_selector(".sum"); assert f.locator("[data-drop]").count() == n - 1 and "Someone shared" in f.inner_text(".heard"); snap(f, "shared")
        for ask, want in (("only mls", "Nothing"), ("100000 odds", "closest"), ("30 matches", "only")): g.fill("#ask", ask); g.click("form .go"); assert want in g.inner_text("#cut"), (ask, g.inner_text("#cut")[:200])
        g.fill("#ask", "<img src=x onerror=alert(1)>"); g.click("form .go"); assert not g.query_selector("#cut img")

        # without a connection it still opens
        g = phone(None, service_workers="allow"); g.evaluate("navigator.serviceWorker.ready"); g.reload(); g.wait_for_selector("#main section"); g.wait_for_timeout(400); g.context.set_offline(True); srv.shutdown(); srv.server_close()
        g.reload(); g.wait_for_selector("#main section, #main .fifty"); assert "Can't reach" not in g.inner_text("main"), "offline"
        chrome.close()
    assert not bad, bad
    print("every screen opens, nothing broken")


main()
