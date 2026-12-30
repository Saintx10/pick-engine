// Starts the app. If an update is just being rolled out and old and new files are mixed, it waits a moment and tries again.
const tries = { get: () => { try { return +(sessionStorage.getItem("nod.tries") || 0); } catch { return 9; } }, set: (n) => { try { sessionStorage.setItem("nod.tries", n); } catch { /* then it doesn't loop */ } } };
import("./pulse.js").catch(() => {});                       // first, so that it hears if the rest breaks
// the look and the code carry the same mark (build.mjs); if they differ, one of them is still the old one
const look = () => getComputedStyle(document.documentElement).getPropertyValue("--mark").trim();
import("./app.js").then(({ MARK }) => { if (look() && look() !== MARK) throw new Error("old and new files are mixed"); tries.set(0); }).catch((e) => {
  const n = tries.get(); if (n >= 5) { if (/mixed/.test(e.message)) return; throw e; }
  tries.set(n + 1); setTimeout(() => location.reload(), 2500);
});
