"""Three friends and a group, on real screens, against a running copy of the profile server (tests/people.sh). python tests/groups.py [folder for pictures] [address]"""
import os, re, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
URL = (sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8799").rstrip("/") + "/"
TAG = str(int(time.time()))[-5:]; ZINO, FEMI, LAT = f"zino_{TAG}", f"femi_{TAG}", f"lat_{TAG}"


def main():
    bad = []
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])

        def phone(size=(390, 844), look="dark"):
            c = chrome.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=2, timezone_id="Africa/Lagos", permissions=["clipboard-read", "clipboard-write"], service_workers="block")
            c.add_init_script("localStorage.getItem('nod.kind')||localStorage.setItem('nod.kind','\"mix\"');delete Navigator.prototype.share;localStorage.setItem('nod.year','\"off\"');localStorage.setItem('nod.news','99');localStorage.setItem('nod.heard','1');localStorage.setItem('nod.nudge',JSON.stringify({day:99999,saved:{n:9,at:99999},joinOff:99999,appOff:99999}));localStorage.setItem('nod.guided','1');localStorage.setItem('nod.look',JSON.stringify({mode:'%s',theme:'space'}))" % look)
            c.route("https://a.espncdn.com/**", lambda r: r.fulfill(status=404, body="")); c.route("https://site.api.espn.com/**", lambda r: r.fulfill(json={"events": []}))
            g = c.new_page(); g.set_default_timeout(12000); g.on("pageerror", lambda e: bad.append(str(e))); g.on("console", lambda m: m.type == "error" and "Failed to load" not in m.text and bad.append(m.text)); return g

        def to(g, at): g.goto(URL + at); g.wait_for_selector("#main > :not([aria-hidden])"); g.wait_for_timeout(500)
        def snap(g, name):
            assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{name} spills sideways"; t = g.inner_text("body"); assert "undefined" not in t and "null" not in t and "NaN" not in t and "%" not in t, (name, t[:300])
            if SHOTS: g.wait_for_timeout(350); g.screenshot(path=str(SHOTS / f"g-{name}.png"))
        def join(g, n): to(g, "#/you"); g.click("[data-do=ask-join]"); g.fill("#name", n); g.fill("#pass", "plantain & 2 eggs"); g.click("#sheet form .btn"); g.wait_for_selector(".who h1"); g.wait_for_timeout(400); g.evaluate("() => fetch('/api/chat/nod').then((r) => r.text())")
        def say(g, t): g.fill("#text", t); g.click(".compose [aria-label=Send]"); expect(g.locator("#said")).to_contain_text(t)

        a, b, c = phone(), phone((320, 568), "light"), phone((1280, 800)); join(a, ZINO); join(b, FEMI)
        to(b, f"#/u/{ZINO}"); b.click(".acts [data-do=follow]"); expect(b.locator(".acts [data-do=follow]")).to_have_text("Following")

        # Zino starts one from People, with Femi in it
        to(a, "#/people"); snap(a, "people"); a.click(".orbit_ a[href='#/chats']"); a.wait_for_selector(".row:has-text('nod')"); snap(a, "none"); a.click("[data-do=new-chat]"); a.click("#sheet [data-do=new-group]"); a.wait_for_selector("#whom .row"); a.fill("#title", "Saturday people"); a.click(f"#whom .row:has-text('{FEMI}')"); snap(a, "new"); a.click("#sheet form .btn")
        a.wait_for_selector(".compose"); expect(a.locator(".chat-top")).to_contain_text("2 people"); snap(a, "empty"); say(a, "who's on tonight?")
        # Femi finds it in Messages, answers, shares a booking code; it is copied with one tap
        to(b, "#/chats"); b.click(".row:has-text('Saturday people')"); expect(b.locator("#said")).to_contain_text("who's on tonight?"); say(b, "me. sending my code"); b.click("[data-do=attach]"); snap(b, "plus"); b.fill("#ticket", "bc7k2f"); b.click("[data-form=code] .btn"); b.wait_for_selector(".code-say"); snap(b, "code"); b.click(".code-say [data-do=copy]"); assert b.evaluate("navigator.clipboard.readText()") == "BC7K2F"
        # Zino sees it without touching anything, then shares a slip two ways: from the plus, and from the slip itself
        expect(a.locator("#said")).to_contain_text("BC7K2F", timeout=9000); at = a.url; to(a, "#/tailor"); a.click("[data-odds='3']"); a.click("[data-keep]"); a.wait_for_timeout(900); a.goto(at); a.wait_for_selector(".compose"); a.click("[data-do=attach]"); a.click("[data-do=attach-slip]"); a.wait_for_selector(".slip-say"); say(a, "mine for the night"); snap(a, "talk"); a.click(".slip-say"); a.wait_for_selector(".pickbox"); a.click("[data-do=send]"); a.click("#people .row:has-text('Saturday people')"); snap(a, "send"); a.click("[data-do=send-now]"); expect(a.locator("#toast")).to_contain_text("Saturday people")
        # said by mistake: tap it, delete it, gone for both. A slip needs a long press, because a tap opens it
        a.goto(at); a.wait_for_selector(".compose"); say(a, "wrong group sorry"); expect(b.locator("#said")).to_contain_text("wrong group sorry", timeout=9000); a.click("text=wrong group sorry"); a.wait_for_selector("#sheet [data-do=unsay]"); snap(a, "one"); a.click("#sheet [data-do=unsay]"); expect(a.locator("#toast")).to_have_text("Deleted"); assert "wrong group" not in a.inner_text("#said"); expect(b.locator("#said")).not_to_contain_text("wrong group", timeout=9000)
        n = a.locator(".slip-say").count(); x = a.locator(".slip-say").last.bounding_box(); a.mouse.move(x["x"] + 20, x["y"] + 20); a.mouse.down(); a.wait_for_timeout(1500); a.mouse.up(); a.wait_for_selector("#sheet [data-do=unsay]"); assert "/group/" in a.url; a.click("#sheet [data-do=unsay]"); a.wait_for_timeout(900); assert a.locator(".slip-say").count() == n - 1; b.click("text=who's on tonight?"); b.wait_for_selector("#sheet [data-do=report]"); assert not b.locator("#sheet [data-do=unsay]").count(); snap(b, "theirs"); b.click("#sheet .shut")
        # in a long talk the name and the menu stay in reach
        [say(a, f"line {i}") for i in range(9)]; snap(a, "long"); assert a.locator(".chat-top").bounding_box()["y"] == 0; a.click(".chat-top [aria-label='People and settings']"); a.wait_for_selector("[data-do=rename]"); a.goto(at); a.wait_for_selector(".compose")
        # the link brings a third, who has no profile yet, on a computer
        a.goto(at); a.wait_for_selector(".compose"); a.click("[data-do=invite]"); a.wait_for_timeout(400); link = re.search(r"https?://\S+/g/[0-9a-f]{16}", a.evaluate("navigator.clipboard.readText()"))[0]; to(c, link.split("/", 3)[3]); expect(c.locator("main")).to_contain_text("Saturday people"); snap(c, "invite"); c.click("[data-do=enter]"); c.fill("#name", LAT); c.fill("#pass", "plantain & 2 eggs"); c.click("#sheet form .btn"); c.wait_for_selector(".compose"); expect(c.locator("#said")).to_contain_text("You joined"); assert "tonight" not in c.inner_text("#said"); say(c, "good evening everybody"); snap(c, "computer")
        # who is in it; a new name; one put out; quiet; leaving
        a.wait_for_timeout(5500); expect(a.locator(".chat-top")).to_contain_text("3 people"); snap(a, "three"); a.click(".chat-top a"); a.wait_for_selector("[data-do=rename]"); snap(a, "about"); a.click("[data-do=rename]"); a.fill("#title", "Sunday people"); a.click("#sheet form .btn"); expect(a.locator(".who h1")).to_have_text("Sunday people"); c.fill("#text", "am i still"); a.click(f"[data-do=member][data-name='{LAT}']"); a.click("#sheet [data-do=put-out]"); a.click("[data-do=put-out-now]"); expect(a.locator(".who")).to_contain_text("2 people"); a.click("[data-do=way-mute]"); a.click("[data-do=mute-now] >> nth=2"); expect(a.locator("[data-do=way-mute]")).to_have_text("Unmute")
        expect(c.locator("main")).to_contain_text("You're not in that group", timeout=9000); snap(c, "out")
        to(a, "#/chats"); snap(a, "list"); to(b, "#/chats"); snap(b, "list-small"); b.click(".row:has-text('Sunday people')"); b.click(".chat-top a"); b.click("[data-do=ask-out]"); b.click("[data-do=out-now]"); expect(b.locator("#toast")).to_contain_text("You left"); a.go_back(); a.wait_for_selector("[data-do=ask-end]"); a.click("[data-do=ask-end]"); a.click("[data-do=end-now]"); expect(a.locator("main")).not_to_contain_text("Sunday people")
        # a chat between two has the plus as well
        to(b, f"#/chat/{ZINO}"); b.click("[data-do=attach]"); b.fill("#ticket", "XY12 99"); b.click("[data-form=code] .btn"); expect(b.locator("#said")).to_contain_text("XY1299"); snap(b, "two"); b.click("[data-do=chat-more]"); b.wait_for_selector("[data-do=wipe]"); snap(b, "more"); b.click("[data-do=wipe]"); expect(b.locator("#toast")).to_have_text("Chat deleted"); expect(b.locator("main")).not_to_contain_text(ZINO)
        chrome.close()
    assert not bad, bad; print("groups: all well")


main()
