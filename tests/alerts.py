"""The phone's half of alerts, in a real browser: the question after the first slip, the switches, an alert arriving, a tap on it. python tests/alerts.py [folder for pictures] (needs tests/people.sh running and a way out to the internet)"""
import json, os, sys, tempfile, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

SHOTS, URL = Path(sys.argv[1]) if len(sys.argv) > 1 else None, "http://localhost:8799/"


def main():
    bad = []
    with sync_playwright() as pw:
        px = {"proxy": {"server": os.environ["HTTPS_PROXY"], "bypass": "localhost,127.0.0.1"}} if os.environ.get("HTTPS_PROXY") else {}
        c = pw.chromium.launch_persistent_context(tempfile.mkdtemp(), executable_path="/usr/bin/google-chrome", headless=True, viewport={"width": 390, "height": 844}, ignore_https_errors=True, timezone_id="Africa/Lagos", args=["--unlimited-storage"], **px)
        c.add_init_script("if (location.protocol === 'about:') throw 0; localStorage.setItem('nod.year','\"off\"'); let P = sessionStorage.perm || 'default'; Object.defineProperty(Notification, 'permission', { get: () => P }); Notification.requestPermission = async () => (P = sessionStorage.perm = window.answer || 'granted');")
        c.grant_permissions(["notifications"], origin="http://localhost:8799"); g = c.pages[0]; g.set_default_timeout(20000); g.on("pageerror", lambda e: str(e) != "0" and bad.append(str(e)))
        snap = lambda n: SHOTS and (g.wait_for_timeout(400), g.screenshot(path=str(SHOTS / f"a-{n}.png")))
        g.goto(URL); g.wait_for_selector("#guide[open]"); g.click("text=Skip"); g.evaluate("navigator.serviceWorker.ready")

        # the first slip saved: a profile. The second: alerts, once. "Not now" is respected; the next slip doesn't ask
        g.goto(URL + "#/tailor"); [g.click(f"[data-do=kind][data-v={k}]") for k in ("football", "basketball", "hockey", "gridiron")]; g.click("[data-odds='3']"); g.click("[data-keep]"); g.wait_for_selector("#sheet[open] [data-do=ask-join]"); g.click("#sheet >> text=Not now"); g.click("[data-odds='5']"); g.click("[data-keep]"); g.wait_for_selector("#sheet[open] [data-do=alerts-on]"); snap("ask"); g.click("#sheet >> text=Not now"); g.click("[data-odds='10']"); g.click("[data-keep]"); g.wait_for_timeout(700); assert not g.locator("#sheet[open]").count()
        # refused: it says how to change it. Then allowed: five switches, and the slips already saved are followed too
        g.click("#you"); g.wait_for_selector("[data-alert=on]"); g.evaluate("window.answer = 'denied'"); g.click("label:has([data-alert=on])"); expect(g.locator("#toast")).to_contain_text("phone's settings"); assert not g.is_checked("[data-alert=on]"); g.evaluate("sessionStorage.perm = 'default'"); g.reload(); g.wait_for_selector("[data-alert=on]")
        followed = []; g.on("request", lambda r: "/api/watch" in r.url and followed.append(json.loads(r.post_data))); g.click("label:has([data-alert=on])"); expect(g.locator("#toast")).to_contain_text("Alerts are on", timeout=40000); g.wait_for_selector("[data-alert=six]"); assert g.locator("[data-alert]:checked").count() == 7; g.wait_for_timeout(1500); assert len(followed) == 3, followed; snap("switches")
        said = []; g.on("request", lambda r: r.url.endswith("/api/alerts") and said.append(json.loads(r.post_data)["prefs"])); g.click("label:has([data-alert=six])"); g.wait_for_timeout(600); assert said[-1] == {"slips": True, "people": True, "fifty": True, "six": False, "live": True, "news": True}; g.reload(); g.wait_for_selector("[data-alert=six]"); assert not g.is_checked("[data-alert=six]")
        # a climb's step is followed as a step
        g.goto(URL + "#/climb"); g.fill("#c-stake", "1000"); g.click("[data-do=climb-odds][data-v='2']"); [g.click("[data-do=climb-more]") for _ in range(3)]; g.click("[data-do=climb-start]"); g.click("[data-do=climb-stake]"); g.wait_for_timeout(1200); assert followed[-1]["label"] == "climb"; g.click("[data-do=climb-undo]"); g.wait_for_timeout(500); assert followed[-1].get("off") is True

        # an alert arrives: with Nod in front it says so inside; behind, the phone shows it, and a tap goes to the right place
        cdp = c.new_cdp_session(g); regs = []; cdp.on("ServiceWorker.workerRegistrationUpdated", lambda e: regs.extend(e["registrations"])); cdp.send("ServiceWorker.enable"); g.wait_for_timeout(500); rid = regs[-1]["registrationId"]
        push = lambda **k: cdp.send("ServiceWorker.deliverPushMessage", {"origin": "http://localhost:8799", "registrationId": rid, "data": json.dumps(k)}); shown = lambda: g.evaluate("navigator.serviceWorker.ready.then((r) => r.getNotifications()).then((n) => n.map((x) => ({ t: x.title, b: x.body, u: x.data.url, i: x.icon, g: x.badge, tag: x.tag, s: x.silent })))")
        push(title="Your slip landed", body="All 4 at 5.02. Well picked.", url="/#/history", tag="slip-1"); g.wait_for_timeout(800); n = shown()
        if n: assert n[0]["t"] == "Your slip landed" and n[0]["i"].endswith("/icon-192.png") and n[0]["g"].endswith("/badge.png"); way = "outside"
        else: expect(g.locator("#island.on")).to_contain_text("Your slip landed"); g.wait_for_timeout(500); snap("inside"); g.click("#island a"); g.wait_for_timeout(500); assert g.url.endswith("#/history"); way = "inside"
        g.goto("about:blank"); g.wait_for_timeout(300); push(title="2 of 4 landed", body="Raptors +4.5 is in. 2 to go at 5.02.", url="/#/s/abc", tag="slip-2"); push(title="3 of 4 landed", body="Lions to win is in. 1 to go at 5.02.", url="/#/s/abc", tag="slip-2"); time.sleep(1); g.goto(URL + "#/today"); g.wait_for_selector(".hero"); n = [x for x in shown() if x["tag"] == "slip-2"]; assert [x["t"] for x in n] == ["3 of 4 landed"], n          # the newer replaces the older
        # off means off
        g.click("#you"); g.wait_for_selector("[data-alert=on]"); g.click("label:has([data-alert=on])"); expect(g.locator("#toast")).to_contain_text("Alerts are off"); assert g.evaluate("navigator.serviceWorker.ready.then((r) => r.pushManager.getSubscription())") is None; c.close()
    assert not bad, bad
    print(f"the phone's half works (in front: {way})")


main()
