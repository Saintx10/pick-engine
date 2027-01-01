"""The page as the Android app shows it: no Notification, no PushManager, no sharing of its own; what it needs it asks the app for (js/phone.js). Needs tests/people.sh. python tests/phone.py [folder]"""
import sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None; URL = "http://localhost:8799/"; NAME = f"app_{str(int(time.time()))[-6:]}"
APP = """(() => { for (const k of ['Notification', 'PushManager']) { delete window[k]; } delete Navigator.prototype.share; window.asked = []; let allowed = false, sub = null;
window.NodApp = { postMessage(t) { const x = JSON.parse(t); asked.push(x); if (!x.id) return; if (x.do === 'alerts') { allowed = !window.refuse; sub = allowed ? { endpoint: 'https://fcm.googleapis.com/fcm/send/' + 'x'.repeat(40) + Math.random(), keys: { p256dh: 'B' + 'a'.repeat(86), auth: 'a'.repeat(22) } } : null; }
setTimeout(() => this.onmessage?.({ data: JSON.stringify({ id: x.id, allowed, ...(sub ? { sub } : {}) }) }), 30); } }; })()"""

with sync_playwright() as pw:
    bad = []; chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])
    def phone(new=False):
        c = chrome.new_context(viewport={"width": 390, "height": 800}, service_workers="block", timezone_id="Africa/Lagos", user_agent="Mozilla/5.0 (Linux; Android 14; TECNO KL4 Build/X) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/120.0.0.0 Mobile Safari/537.36 NodApp/10"); c.add_init_script(APP); c.add_init_script("localStorage.setItem('nod.year','\"off\"');" + ("" if new else "localStorage.setItem('nod.guided','1');localStorage.setItem('nod.news','99')"))
        g = c.new_page(); g.set_default_timeout(12000); g.on("pageerror", lambda e: bad.append(str(e))); g.on("console", lambda m: m.type == "error" and "Failed to load" not in m.text and "CORS" not in m.text and bad.append(m.text)); g.goto(URL); g.wait_for_selector("nav a"); return g
    asked = lambda g: [x["do"] for x in g.evaluate("asked")]; snap = lambda g, n: SHOTS and (g.wait_for_timeout(400), g.screenshot(path=str(SHOTS / f"p-{n}.png")))
    # the first time: the whole tour, to its end, where alerts are offered and the app is asked for them
    g = phone(True); g.wait_for_selector("#guide[open]"); g.click("#guide [data-do=guide-next] >> nth=0")
    seen = []
    for _ in range(40):
        g.wait_for_timeout(700)
        if g.locator("#guide [data-do=guide-alerts]").count(): break
        seen.append(g.inner_text(".far_ span") + " " + g.inner_text(".card_ h1"))
        g.locator("#guide [data-do=guide-next]").last.click()
    print(seen); snap(g, "tour"); g.click("#guide [data-do=guide-alerts]"); expect(g.locator("#toast")).to_contain_text("Alerts are on"); assert "alerts" in asked(g) and "bars" in asked(g) and "ready" in asked(g)
    assert not g.locator("a[href='/nod.apk']").count(), "nothing to download in here"; g.click("#getapp"); assert "share" in asked(g)
    # a profile; every screen; the switches; no; off again
    g.goto(URL + "#/you"); g.click("[data-do=ask-join]"); g.fill("#name", NAME); g.fill("#pass", "plantain & 2 eggs"); g.click("#sheet form .btn"); g.wait_for_selector(".who h1"); g.wait_for_timeout(1200); g.evaluate("document.querySelector('#sheet').close()")
    for h in ("today", "card", "tailor", "climb", "people", "chats", "best", "history", "calls", "saved", "circle", "move", "chat/nod", "you"): g.goto(URL + "#/" + h); g.wait_for_timeout(500); t = g.inner_text("body"); assert "undefined" not in t and "NaN" not in t and "null" not in t, h; assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), h
    g.click("[data-v=settings]"); assert g.is_checked("[data-alert=on]"); snap(g, "settings"); g.click("label:has([data-alert=on])"); expect(g.locator("#toast")).to_contain_text("Alerts are off"); assert "silence" in asked(g); g.evaluate("window.refuse = 1"); g.click("label:has([data-alert=on])"); g.wait_for_timeout(900); assert not g.is_checked("[data-alert=on]"); n = asked(g).count("settings"); g.click("label:has([data-alert=on])"); g.wait_for_timeout(500); assert asked(g).count("settings") == n + 1, "after a no, the phone's own settings are opened"
    # back: a sheet, a page, a screen, and then out of the way. An alert that arrives while it is open; a tap on one
    g.goto(URL + "#/chats"); g.goto(URL + "#/chat/nod"); g.wait_for_selector(".chat-top"); g.click("[data-do=chat-more]"); back = lambda: g.evaluate("nodPhone('back') === true"); assert back(); g.wait_for_timeout(300); assert not g.locator("#sheet[open]").count(); assert back(); g.wait_for_timeout(500); assert "#/chats" in g.url, g.url; assert back(); g.wait_for_timeout(500); assert "#/today" in g.url; assert not back()
    g.evaluate("nodPhone('alert', { title: 'Your slip landed', body: 'All 4', url: '/#/history', tag: 'slip-1' })"); expect(g.locator("#island")).to_contain_text("Your slip landed"); snap(g, "alert"); g.evaluate("nodPhone('go', '#/chat/nod')"); g.wait_for_selector(".chat-top"); chrome.close()
    assert not bad, bad; print("the page in the app: everything works")
