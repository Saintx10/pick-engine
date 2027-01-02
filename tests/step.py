"""A climb's step made your own way, its booking code, and a climb sent to a whole group. Needs tests/people.sh. Usage: tests/step.py [folder for screenshots]"""
import sys, time; from pathlib import Path; from playwright.sync_api import sync_playwright, expect
URL, OUT, T = "http://localhost:8799/", Path(sys.argv[1]) if len(sys.argv) > 1 else None, format(int(time.time()), "x")[-5:]
A, B, wrong = f"kay{T}", f"jon{T}", []
if OUT: OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as w:
    b = w.chromium.launch(executable_path="/usr/bin/google-chrome")
    def phone():
        x = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, service_workers="block", timezone_id="Africa/Lagos"); x.grant_permissions(["clipboard-read", "clipboard-write"], origin=URL); g = x.new_page(); g.on("pageerror", lambda e: wrong.append(str(e)))
        g.add_init_script("for (const [k, v] of Object.entries({ guided: '1', year: '\"off\"', news: '99', heard: '1', alertsAsked: '1', hailed: String(Date.now() + 1e9) })) localStorage.setItem('nod.' + k, v); const d = Math.floor((Date.now() + 36e5) / 864e5), x = { n: 9, at: d }; localStorage.setItem('nod.nudge', JSON.stringify({ day: d, two: d, bell: x, app: x, join: x, saved: x }))"); return g
    snap = lambda g, n: OUT and g.screenshot(path=str(OUT / f"{n}.png"), full_page=True)
    to = lambda g, h: (g.evaluate("(h) => { location.hash = h; }", h), g.wait_for_timeout(900))
    quiet = lambda g: (g.evaluate("() => { const s = document.querySelector('#sheet'); if (s.open) s.close(); }"), g.wait_for_timeout(200))
    join = lambda g, n: (g.fill("#name", n), g.fill("#pass", "plantain & 2 eggs"), g.click("#sheet form .btn"), g.wait_for_selector("#sheet form", state="detached", timeout=20000), g.wait_for_timeout(1500), quiet(g))
    g = phone(); g.goto(URL + "#/climb"); g.fill("#c-stake", "1000"); g.click("[data-do=climb-odds][data-v='2']"); [g.click("[data-do=climb-more]") for _ in range(4)]; g.click("[data-do=climb-start]"); g.click("[data-do=kind][data-v=mix]")
    rows = g.locator(".step_ li"); n = lambda: rows.count(); price = lambda: float(g.inner_text("h2.head b >> nth=0")); picks = lambda: g.eval_on_selector_all(".step_ .what", "(l) => l.map((a) => a.getAttribute('href'))")
    expect(g.locator(".step_")).to_be_visible(); assert abs(price() - 2) < .35, price(); assert g.locator(".more_ li").count() == 5; snap(g, "step")
    # how many, what each pays, what the step pays
    for _ in range(2): g.click("[data-do=step-legs][data-v='1']")
    want = int(g.inner_text(".three_ output >> nth=0")); assert n() == want, (n(), want); g.click("[data-do=step-legs][data-v='0']"); was = price(); [g.click("[data-do=step-odds][data-v='-1']") for _ in range(5)]; assert price() < was, (price(), was); assert "counts on about" in g.inner_text("main"); g.click("[data-do=step-odds][data-v='0']")
    g.click("[data-do=step-legs][data-v='1']"); g.click("[data-do=step-each][data-v='1']"); k = n(); assert all(1.28 <= float(x) <= 1.6 for x in g.eval_on_selector_all(".swap_", "(l) => l.map((x) => x.textContent)")), g.locator(".step_").inner_text(); g.click("[data-do=step-legs][data-v='0']"); g.click("[data-do=step-each][data-v='0']"); g.click("[data-do=step-odds][data-v='0']") if g.locator("[data-do=step-odds][data-v='0']").count() else None
    # by hand: one on, its pick swapped, one off; it stays over a reload
    k = n(); first = g.get_attribute(".pick_ >> nth=0", "data-id"); assert float(g.inner_text(".pick_ >> nth=0")) >= 1.5; g.click(".pick_ >> nth=0"); assert n() == k + 1 and "Your own slip" in g.inner_text("main"); a = picks(); g.click(f".swap_[data-id='{first}']"); z = picks(); assert a != z and [x.split("/")[2] for x in a] == [x.split("/")[2] for x in z]
    g.click(".step_ [data-do=step-off] >> nth=0"); assert n() == k; g.click("[data-do=step-min][data-v='1.1']"); assert float(g.inner_text(".pick_ >> nth=0")) >= 1.1; g.click("[data-do=step-more]"); assert g.locator(".more_ li").count() > 5; a = picks(); snap(g, "own"); g.reload(); g.wait_for_selector(".step_"); assert picks() == a
    # the code: the same slip afterwards, whatever the prices do
    g.click("[data-do=ticket]"); expect(g.locator(".ticket__ b")).to_have_text("TRY7K2"); assert g.get_attribute("#sheet a.btn", "href").endswith("shareCode=TRY7K2"); snap(g, "code"); g.click("#sheet [data-do=copy]"); assert g.evaluate("navigator.clipboard.readText()") == "TRY7K2"; quiet(g); assert picks() == a
    g.click("[data-do=climb-stake]"); g.wait_for_selector("[data-do=climb-undo]"); assert g.locator(".list a.line").count() == len(a); g.click("[data-do=climb-undo]"); g.wait_for_selector(".step_, .truth")
    while n(): g.click(".step_ [data-do=step-off] >> nth=0")
    assert "Your slip is empty" in g.inner_text("main"); g.click("[data-do=step-nod]"); assert n() > 0
    # the slip built under Matches, taken for the step
    to(g, "#/card"); g.click("button.add >> nth=0"); g.click("button.add >> nth=1"); to(g, "#/climb"); g.click("[data-do=step-mine]"); assert n() == 2; g.click("[data-do=climb-another], [data-do=step-nod]")
    for h in ("today", "tailor"): to(g, f"#/{h}"); h == "tailor" and g.click("[data-odds='5']"); expect(g.locator("[data-do=ticket]").first).to_be_visible()
    snap(g, "tailor")
    # one that missed: deleted, brought back, deleted again; and by itself after a day
    def fall(hours): g.evaluate("(h) => { const b = JSON.parse(localStorage['nod.climbs']), t = new Date(Date.now() - h * 36e5).toISOString(); b.list[0].rungs = [{ day: '2026-12-30', made: Date.now() - h * 36e5, legs: [{ id: 'z', bet: 'home', say: 'Ajax to win', odds: 2, home: 'Ajax', away: 'PSV', kickoff: t, sport: 'football', result: 'lost', final: '0-1' }] }]; localStorage['nod.climbs'] = JSON.stringify(b); }", hours); g.reload(); g.wait_for_selector(".peak")
    kept = g.evaluate("localStorage['nod.climbs']"); to(g, "#/climb"); fall(5); assert "The climb is over" in g.inner_text(".peak"); snap(g, "fell"); g.click("[data-do=climb-gone]"); g.wait_for_selector(".peak.blank"); g.click("#toast button"); g.wait_for_selector(".peak.bad"); g.click("[data-do=climb-close]"); g.wait_for_selector("text=Earlier climbs"); snap(g, "earlier"); g.click(".row [data-do=climb-gone]"); g.wait_for_timeout(300); assert "Earlier climbs" not in g.inner_text("main")
    g.evaluate("(k) => { localStorage['nod.climbs'] = k; }", kept); g.reload(); g.wait_for_selector(".peak"); fall(30); assert g.locator(".peak.blank").count() and "Earlier climbs" not in g.inner_text("main"); g.evaluate("(k) => { localStorage['nod.climbs'] = k; }", kept); g.reload(); g.wait_for_selector(".step_")
    # into a group: whoever is in it sees the climb and gets on
    z = phone(); z.goto(URL + "#/you"); z.click("[data-do=ask-join]"); join(z, B); to(g, "#/you"); g.click("[data-do=ask-join]"); join(g, A); to(g, "#/chats"); g.evaluate("() => fetch('/api/group', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: 'Saturday people', people: [] }) }).then((r) => r.json()).then((r) => { window.G = r.group; })"); link = g.evaluate("G.link"); gid = g.evaluate("G.id"); z.goto(URL + f"#/join/{link}"); z.click("[data-do=enter]"); z.wait_for_url(f"**/group/{gid}")
    to(g, "#/climb"); g.click("[data-do=climb-with]"); g.click(f"[data-to='#{gid}']"); assert g.inner_text("[data-do=send-now]") == "Ask Saturday people"; snap(g, "ask"); g.click("[data-do=send-now]"); expect(g.locator("#toast")).to_contain_text("in the group"); to(z, "#/chats"); to(z, f"#/group/{gid}"); z.wait_for_selector(".climb-say"); assert "₦1,000" in z.inner_text(".climb-say") or "1,000" in z.inner_text(".climb-say"); snap(z, "group"); z.click(".climb-say .go_"); z.click("[data-do=climb-come]"); z.wait_for_selector("section.rope_"); assert f"With {A}" in z.inner_text("section.rope_")
    # and from the conversation's own +
    to(g, f"#/group/{gid}"); g.click("[data-do=attach]"); g.click("[data-do=climb-here]"); snap(g, "which"); g.click("[data-do=climb-put]"); expect(g.locator(".climb-say")).to_have_count(2); assert not wrong, wrong; b.close()
print("a step your own way, its code, and a climb in a group")
