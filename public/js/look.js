// THE LOOK: light, dark or whatever the phone is set to, and a world (its sky, its colours, the shape of its globe) that works in both. Runs before anything is drawn, so nothing flashes.
(() => {
  const root = document.documentElement, sun = matchMedia("(prefers-color-scheme: light)"), THEMES = ["space", "eclipse", "saturn", "aurora", "deep", "neon"], MODES = ["dark", "light", "auto"];
  let now = { mode: "dark", theme: "space" }; try { now = { ...now, ...JSON.parse(localStorage.getItem("nod.look") || "{}") }; } catch { /* then as it comes */ }
  const wear = () => {
    if (!THEMES.includes(now.theme)) now.theme = "space"; if (!MODES.includes(now.mode)) now.mode = "dark";
    root.dataset.theme = now.theme; root.dataset.mode = now.mode === "auto" ? (sun.matches ? "light" : "dark") : now.mode;
    const paint = () => { const m = document.querySelector("meta[name=theme-color]"); if (m && document.body) m.content = getComputedStyle(root).backgroundColor; }; document.body ? paint() : addEventListener("DOMContentLoaded", paint); addEventListener("load", paint, { once: true });
  };
  const turned = () => { if (now.mode === "auto" && root.dataset.mode !== (sun.matches ? "light" : "dark")) { wear(); dispatchEvent(new Event("look")); } };
  sun.addEventListener("change", turned); document.addEventListener("visibilitychange", turned);         // some phones change it while Nod is out of sight and say nothing
  window.look = { THEMES, MODES, get now() { return { ...now }; }, set(x) { now = { ...now, ...x }; try { localStorage.setItem("nod.look", JSON.stringify(now)); } catch { /* only for now, then */ } wear(); dispatchEvent(new Event("look")); } };
  // a world that a phone can't carry: if Nod dies twice within seconds of opening in it, without ever being put away, it opens as Space again (app.js says so)
  const KEY = "nod.tried", put = (n) => { try { n ? localStorage.setItem(KEY, n) : localStorage.removeItem(KEY); } catch { /* nothing to remember it by */ } }, fine = () => put(0);
  let n = 0; try { n = +localStorage.getItem(KEY) || 0; } catch { /* as if it was the first time */ }
  if (now.theme !== "space") { if (n >= 2) { window.look.fell = now.theme; now.theme = "space"; try { localStorage.setItem("nod.look", JSON.stringify(now)); } catch { /* it couldn't have got here */ } fine(); } else { put(n + 1); setTimeout(fine, 12e3); addEventListener("pagehide", fine); document.addEventListener("visibilitychange", () => document.hidden && fine()); } }
  wear();
})();
