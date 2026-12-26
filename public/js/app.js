// Nod. Reads what the brain wrote (board.json, results.json), draws the screen in the address, listens for taps.
import { esc, longDay, toast } from "./ui.js";
import { FEATURES, tailorDoes, markKept, choose } from "./screens.js";
import { match } from "./match.js";

const $ = (s) => document.querySelector(s), main = $("#main"), box = $("#match");
let board = null, results = null, at = "today", seen = 0, install = null;

async function get(name) {
  const r = await fetch(name, { cache: "no-cache" });
  if (!r.ok) throw new Error(name);
  return r.json();
}

async function load(quiet) {
  if (!quiet) document.body.classList.add("nodding");
  try {
    [board, results] = await Promise.all([get("/board.json"), get("/results.json")]);
    board.features ||= {}; seen = Date.now();
    $("#date").textContent = longDay(board.day);
    await markKept(board);
    draw(quiet);
  } catch {
    if (!board) main.innerHTML = `<section><h1>Can't reach today's picks</h1><p>Check your connection, then try again.</p><button class="go" data-again>Try again</button></section>`;
    else if (!quiet) toast("No connection. Showing the last picks it had.");
  } finally { document.body.classList.remove("nodding"); }
}

function foot() {
  const hour = (board.priced || board.made || "").slice(11, 16), standalone = matchMedia("(display-mode: standalone)").matches || navigator.standalone;
  return `<footer>${hour ? `<p>Prices are what Football.com and SportyBet were selling at ${esc(hour)}. They move, so check before you play.</p>` : ""}<p>For adults, 18 and over. No pick is certain. Only play with money you can afford to lose.</p>${standalone ? "" : `<p><button data-install>Put Nod on your phone</button></p>`}</footer>`;
}

function draw(quiet) {
  const f = FEATURES.find((x) => x.id === at && x.draw) || FEATURES[0], y = scrollY, typing = document.activeElement?.id === "ask";
  if (quiet && (typing || box.open)) return;                  // never pull the page from under someone
  main.innerHTML = f.draw(board, results) + foot();
  $("#nav").innerHTML = FEATURES.filter((x) => x.nav).map((x) => `<a href="#/${x.id}"${x.id === f.id ? ' aria-current="page"' : ""}>${x.nav}</a>`).join("");
  document.title = f.id === "today" ? "Nod: football picks with reasons" : `${f.nav} | Nod`;
  if (quiet) scrollTo(0, y);
}

function route() {
  const [, a = "today", b, c] = location.hash.split("/");
  if (!board) { at = a; return; }
  if (a === "match") { open(b, c); return; }
  if (a === "slip") { tailorDoes.open(board, b, decodeURIComponent(c || "")); history.replaceState(null, "", "#/tailor"); at = "tailor"; } else at = FEATURES.some((f) => f.id === a && f.draw) ? a : "today";
  if (box.open) box.close();
  draw(); scrollTo(0, 0);
}

function open(id, bet) {
  const p = board.picks.find((x) => x.id === id);
  if (!p) { history.replaceState(null, "", "#/" + at); draw(); return; }
  if (!main.querySelector("section, .fifty")) draw();
  box.innerHTML = match(p, board, bet);
  if (!box.open) box.showModal();
  box.scrollTop = 0; box.querySelector("h1").tabIndex = -1; box.querySelector("h1").focus({ preventScroll: true });
}
const shut = () => { if (box.open) box.close(); };
box.addEventListener("close", () => { if (location.hash.startsWith("#/match")) { if (history.state?.in) history.back(); else history.replaceState(null, "", "#/" + at); } });
box.addEventListener("click", (e) => { if (e.target === box) shut(); });

document.addEventListener("click", async (e) => {
  const t = e.target.closest("[data-match],[data-shut],[data-again],[data-install],[data-league],[data-which],[data-try],[data-swap],[data-drop],[data-keep],[data-share],[data-forget]");
  if (!t) return;
  const d = t.dataset, again = (sel) => { draw(); if (sel) $(sel)?.focus({ preventScroll: true }); };
  if ("shut" in d) shut();
  else if (d.match) { history.pushState({ in: true }, "", `#/match/${d.match}${d.bet ? "/" + d.bet : ""}`); open(d.match, d.bet); }
  else if ("again" in d) load();
  else if ("league" in d) { choose.league(d.league); const x = $(".chips").scrollLeft; again(`[data-league="${CSS.escape(d.league)}"]`); $(".chips").scrollLeft = x; }
  else if ("which" in d) { choose.which(d.which); again(`[data-which=${d.which}]`); }
  else if ("try" in d) { tailorDoes.try(board, d.try); draw(); $("#cut").scrollIntoView({ block: "center" }); }
  else if ("swap" in d) { tailorDoes.swap(board, +d.swap); again(`[data-swap="${d.swap}"]`); }
  else if ("drop" in d) { tailorDoes.drop(board, +d.drop); draw(); }
  else if ("keep" in d) { tailorDoes.keep(board); again("[data-keep]"); }
  else if ("share" in d) tailorDoes.share(board);
  else if ("forget" in d) { tailorDoes.forget(board, +d.forget); draw(); }
  else if ("install" in d) {
    if (install) { install.prompt(); install = null; }
    else toast(/iphone|ipad/i.test(navigator.userAgent) ? "Tap the share button, then Add to Home Screen." : "Open your browser's menu, then Add to Home screen.");
  }
});
document.addEventListener("submit", (e) => { e.preventDefault(); const a = $("#ask"); tailorDoes.submit(board, a.value); a.blur(); draw(); $("#cut")?.scrollIntoView({ block: "start" }); });
document.addEventListener("keydown", (e) => { if (e.target.id === "ask" && e.key === "Enter" && !e.shiftKey) { e.preventDefault(); e.target.form.requestSubmit(); } });
document.addEventListener("input", (e) => { if (e.target.id === "stake") $(".stake output").textContent = tailorDoes.stake(e.target.value); });
addEventListener("hashchange", route);
addEventListener("popstate", () => { if (!location.hash.startsWith("#/match")) shut(); });
addEventListener("beforeinstallprompt", (e) => { e.preventDefault(); install = e; });
document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - seen > 3 * 60e3) load(true); });
setInterval(() => { if (!document.hidden && board) load(true); }, 5 * 60e3);
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});

at = (location.hash.split("/")[1] || "today").replace(/^(match|slip)$/, "today");
await load();
if (/^#\/(match|slip)/.test(location.hash)) route();
