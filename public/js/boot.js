// Starts the app. If an update is just being rolled out and old and new files are mixed, it waits a moment and tries again.
const tries = { get: () => { try { return +(sessionStorage.getItem("nod.tries") || 0); } catch { return 9; } }, set: (n) => { try { sessionStorage.setItem("nod.tries", n); } catch { /* then it doesn't loop */ } } };
import("./pulse.js").catch(() => {});                       // first, so that it hears if the rest breaks
import("./app.js").then(() => tries.set(0), (e) => {
  const n = tries.get(); if (n >= 5) throw e;
  tries.set(n + 1); setTimeout(() => location.reload(), 2500);
});
