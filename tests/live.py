"""Is the real site well? Opens every screen like a phone would and reads it; nothing is written anywhere. python tests/live.py [address] [the release it should be]"""
import os
import re
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

U = (sys.argv[1] if len(sys.argv) > 1 else "https://nodpicks.pages.dev").rstrip("/") + "/"
MARK = sys.argv[2] if len(sys.argv) > 2 else ""
SCREENS = {"today": "One Fifty", "card": "Find", "tailor": "Type any odds", "climb": "climb", "people": "", "best": "", "chats": "", "history": "", "calls": "Nod", "you": ""}


def css() -> str:
    try:
        return re.search(r"--mark:\s*([\w-]+)", urllib.request.urlopen(urllib.request.Request(f"{U}app.css?look={time.time()}", headers={"User-Agent": "Mozilla/5.0 nod-guard"}), timeout=20).read().decode()).group(1)
    except Exception as e:
        return f"? {e}"


def look() -> list:
    bad = []
    with sync_playwright() as w:
        p = os.environ.get("HTTPS_PROXY")
        b = w.chromium.launch(executable_path="/usr/bin/google-chrome", **({"proxy": {"server": p}} if p else {}))
        c = b.new_context(viewport={"width": 390, "height": 844}, ignore_https_errors=bool(p), timezone_id="Africa/Lagos", service_workers="block")
        g = c.new_page()
        g.on("pageerror", lambda e: bad.append(f"A fault on the page: {e}"))
        g.add_init_script("localStorage.setItem('nod.guided','1');localStorage.setItem('nod.year','\"off\"');localStorage.setItem('nod.news','99');localStorage.setItem('nod.nudge',JSON.stringify({day:99999,joinOff:99999,appOff:99999}))")
        for h, word in SCREENS.items():
            if len(bad) > 2: break                                 # enough to know
            try:
                g.goto(f"{U}#/{h}"); g.wait_for_selector("#main .page:not([aria-hidden])", timeout=20000); g.wait_for_timeout(1200); t = g.inner_text("main")
                if len(t.strip()) < 20 or word.lower() not in (t + g.inner_html("main")).lower(): bad.append(f"{h} came up empty")
                if "No connection" in t: bad.append(f"{h} can't read the day")
            except Exception as e:
                bad.append(f"{h} didn't open: {str(e).splitlines()[0][:120]}")
        b.close()
    return bad


if __name__ == "__main__":
    for _ in range(40):                                            # a release takes a minute or two to arrive
        if not MARK or css() == MARK: break
        time.sleep(15)
    else: sys.exit(f"The release never arrived: {css()} is up, not {MARK}")
    bad = look()
    if bad: time.sleep(25); bad = look()                           # once can be the weather
    if bad: sys.exit("; ".join(dict.fromkeys(bad))[:400])
    print("The site is well")
