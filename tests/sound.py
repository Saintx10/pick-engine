"""The music and the small sounds: quiet enough, quick to make, off when told, resting when Nod is out of sight. python tests/sound.py [address]"""
import sys
from playwright.sync_api import sync_playwright
URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8799").rstrip("/") + "/"
with sync_playwright() as w:
    c = w.chromium.launch(executable_path="/usr/bin/google-chrome").new_context(viewport={"width": 390, "height": 844}, service_workers="block"); g = c.new_page(); bad = []; g.on("pageerror", lambda e: bad.append(str(e)))
    g.add_init_script("localStorage.getItem('nod.guided')||localStorage.setItem('nod.guided','1');localStorage.setItem('nod.news','99');localStorage.setItem('nod.nudge',JSON.stringify({day:99999}));const s=AudioBufferSourceNode.prototype.start;AudioBufferSourceNode.prototype.start=function(...a){if(this.loop)window.tune=this.buffer;return s.apply(this,a)};const o=OscillatorNode.prototype.start;window.blips=0;OscillatorNode.prototype.start=function(...a){if(this.context instanceof AudioContext)window.blips++;return o.apply(this,a)}")
    st = lambda: g.evaluate("import('/js/sound.js').then(m=>m.state())")
    g.goto(URL); g.wait_for_selector("#main > :not([aria-hidden])"); g.wait_for_timeout(800); assert st() == {"on": False, "bed": 0, "playing": ""}, "silent until touched"
    t = g.evaluate("performance.now()"); g.click("nav a >> nth=1"); [g.wait_for_timeout(20) for _ in range(400) if not g.evaluate("!!window.tune")]; made = g.evaluate("performance.now()") - t; g.wait_for_selector("#toast.on >> text=Quiet music is on"); g.wait_for_timeout(3500); s = st(); assert s["on"] and s["playing"] and s["bed"] > .08, s
    m = g.evaluate("(()=>{const b=window.tune,d=b.getChannelData(0);let q=0,p=0;for(const x of d){q+=x*x;p=Math.max(p,Math.abs(x))}const w=Math.round(b.sampleRate*.02),e=Math.abs(d[0]-d[d.length-1]);return{sec:b.duration,rms:Math.sqrt(q/d.length),peak:p,seam:e}})()"); import math; loud = 20 * math.log10(m["rms"] * s["bed"])
    print(f"made in {made:.0f} ms, {m['sec']:.1f} s long, {loud:.0f} dB on average, seam {m['seam']:.3f}"); assert -46 < loud < -30 and m["seam"] < .05
    n = g.evaluate("window.blips"); g.click("nav a >> nth=2"); g.wait_for_timeout(200); assert g.evaluate("window.blips") > n, "a tap has a sound"
    # every other piece: made on the phone, about as loud, without a seam; the one before it fades away
    g.click("#sound"); assert g.locator("#sheet [data-do=piece]").count() == 8
    for k in ("bus", "orbit", "harmattan", "tide", "sunday", "lights"):
        t = g.evaluate("window.tune=null;performance.now()"); g.click(f"#sheet [data-do=piece][data-v={k}]"); [g.wait_for_timeout(20) for _ in range(500) if not g.evaluate("!!window.tune")]; made = g.evaluate("performance.now()") - t; g.wait_for_timeout(1700); s = st(); assert s["playing"] == k and s["bed"] > .08, (k, s)
        m = g.evaluate("(()=>{const b=window.tune,d=b.getChannelData(0);let q=0;for(const x of d)q+=x*x;return{sec:b.duration,rms:Math.sqrt(q/d.length),seam:Math.abs(d[0]-d[d.length-1])}})()"); loud = 20 * math.log10(m["rms"] * s["bed"]); print(f"{k}: {made:.0f} ms, {m['sec']:.0f} s long, {loud:.0f} dB, seam {m['seam']:.3f}"); assert -46 < loud < -29 and m["seam"] < .08, k
    [g.click(f"#sheet [data-sound={k}]") or g.wait_for_timeout(600) for k in ("music", "taps")]; g.wait_for_timeout(900); assert not st()["on"]; g.click("#sheet .shut"); assert g.get_attribute("#sound", "aria-pressed") == "false"; n = g.evaluate("window.blips"); g.click("nav a >> nth=0"); g.wait_for_timeout(200); assert g.evaluate("window.blips") == n
    g.reload(); g.wait_for_timeout(1000); g.click("nav a >> nth=1"); g.wait_for_timeout(800); assert not st()["on"], "stays off"; g.click("#sound"); g.click("#sheet [data-do=piece][data-v=drift]"); g.click("#sheet [data-sound=taps]"); g.click("#sheet .shut"); g.wait_for_timeout(5000); assert st()["bed"] > .08
    g.goto(URL + "#/you"); g.wait_for_selector("[data-sound=music]"); g.click("[data-sound=music]"); g.wait_for_timeout(900); assert st()["bed"] < .01 and st()["on"]; assert not bad, bad; print("the sound works")
