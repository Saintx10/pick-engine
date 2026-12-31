"""The new year's sky: on its two days, once a day, out of the way of whoever came for something else, and gone on the third. python tests/newyear.py (needs tests/people.sh running)"""
from playwright.sync_api import sync_playwright, expect

URL = "http://localhost:8799/"


def main():
    bad = []
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])

        def phone(at, guided=True, size=(390, 844), **more):
            c = chrome.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id="Africa/Lagos", service_workers="block", **more); c.add_init_script(f"const D=Date,skew=D.parse('{at}+01:00')-D.now();Date=class extends D{{constructor(...a){{a.length?super(...a):super(D.now()+skew)}}static now(){{return D.now()+skew}}}};localStorage.setItem('nod.news','99');localStorage.setItem('nod.heard','1');" + ("localStorage.setItem('nod.guided','1');" if guided else ""))
            g = c.new_page(); g.on("pageerror", lambda e: bad.append(str(e))); return g
        sky = lambda g: g.locator("#year")
        g = phone("2027-01-01T09:00"); g.goto(URL); expect(sky(g)).to_be_visible(); expect(sky(g)).to_have_class("said_", timeout=15000); expect(sky(g)).to_contain_text("Happy new year"); expect(sky(g)).to_have_count(0, timeout=15000); expect(g.locator(".hello h1")).to_have_text("Happy new year"); g.reload(); g.wait_for_selector(".hello"); g.wait_for_timeout(600); expect(sky(g)).to_have_count(0)
        g.click("[data-do=year]"); expect(sky(g)).to_be_visible(); g.click("#year button"); expect(sky(g)).to_have_count(0); expect(g.locator("[data-do=wish]")).to_be_visible()
        g = phone("2028-01-02T23:00", size=(320, 568), color_scheme="light"); g.goto(URL); expect(sky(g)).to_be_visible(); g.keyboard.press("Escape"); expect(sky(g)).to_have_count(0); assert g.evaluate("document.documentElement.scrollWidth <= innerWidth")
        g = phone("2027-01-01T09:00", guided=False); g.goto(URL); expect(sky(g)).to_be_visible(); assert not g.locator("#guide[open]").count(); g.click("#year"); expect(g.locator("#guide[open]")).to_be_visible()                  # somebody new: the sky first, then the tour
        g = phone("2027-01-01T09:00", reduced_motion="reduce"); g.goto(URL); expect(sky(g)).to_have_class("said_"); expect(sky(g)).to_have_count(0, timeout=9000)
        for at, hash_ in (("2027-01-03T00:05", ""), ("2026-12-31T23:50", ""), ("2027-01-01T09:00", "#/card")):
            g = phone(at); g.goto(URL + hash_); g.wait_for_selector("#main > :not([aria-hidden])"); g.wait_for_timeout(700); expect(sky(g)).to_have_count(0)
            if not hash_: expect(g.locator(".hello h1")).not_to_contain_text("new year"); expect(g.locator("[data-do=wish]")).to_have_count(0)
        chrome.close()
    assert not bad, bad
    print("the new year comes, and goes")


main()
