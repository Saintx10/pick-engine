// SLIPS: ask for one ("5 fixtures, 20 odds"), pick your own, lock and share it, follow it, and keep the history. Everything
// stays on this phone; only a shared slip's picks (never who made it) go out, under a short code.
'use strict';
const SL = {tab: "ask", n: store.get("bb-n") || "", odds: store.get("bb-odds") || "", made: null, friend: null};
const post = (u, b) => fetch(u, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(b)}).then(r => r.ok ? r.json() : null).catch(() => null);
const keepSlip = (legs, locked) => post("api/slip", {id: String(devId()), day: boardDate(), keys: legs.map(l => l.key), total: total(legs), locked});
function lockKeys(keys, name) {
  const x = lockSlip(keys, name); if (!x) return toast("Nothing to lock");
  keepSlip(x.legs, true); track("slip_lock", String(x.legs.length)); buzz([20, 30, 20]); toast("Locked"); closeAll(); SL.tab = "mine"; go("slips");
}
async function shareLegs(legs, name) {
  track("share", "slip");
  const r = await keepSlip(legs, false);
  share(slipText(legs, name || "My slip"), r?.code ? SITE() + "#c=" + r.code : slipLink(legs.map(l => l.key)));
}
ACT.stab = v => { SL.tab = v; render(); };
TYPE.sn = v => { SL.n = v; store.set("bb-n", v); };
TYPE.sodds = v => { SL.odds = v; store.set("bb-odds", v); };
ACT.make = () => { SL.made = slipFor(parseFloat(String(SL.odds).replace(",", ".")), allPicks(), Date.now(), Number(SL.n) || 0); track("slip_build", `${SL.n}-${SL.odds}`); render(); };
ACT.quick = v => { [SL.n, SL.odds] = v.split("x"); store.set("bb-n", SL.n); store.set("bb-odds", SL.odds); ACT.make(); };
const madeKeys = () => SL.made.options[0].legs.map(x => x.key);
const withKey = k => ({...findLeg(k), key: k});
ACT.madelock = () => { const k = madeKeys(); SL.made = null; lockKeys(k, "Asked"); };
ACT.madeshare = () => shareLegs(madeKeys().map(withKey));
ACT.madeadd = () => { saveSlip(madeKeys()); SL.tab = "own"; SL.made = null; render(); };
ACT.ownlock = () => { const k = slip().filter(findLeg); saveSlip([]); lockKeys(k, "Mine"); };
ACT.ownshare = () => shareLegs(slip().filter(findLeg).map(withKey));
ACT.owndrop = (_, b) => sure("drop", b) && (saveSlip([]), render());
ACT.lshare = id => { const x = locks().find(l => l.id === id); x && shareLegs(x.legs, x.from); };

const askT = () => { const m = SL.made, o = m?.options?.[0];
  return `<form class="panel" data-send="make"><div class="two"><label class="small dim">Fixtures<input inputmode="numeric" data-type="sn" value="${esc(SL.n)}" placeholder="any" autocomplete="off"></label>
      <label class="small dim">Total odds<input inputmode="decimal" data-type="sodds" value="${esc(SL.odds)}" placeholder="10" autocomplete="off"></label></div>
      <button class="btn go gap">Build it</button></form>
    <div class="pills">${[["", "2"], ["3", "5"], ["5", "15"], ["8", "50"], ["10", "100"]].map(([n, v]) => `<button data-act="quick:${n}x${v}">${n ? n + " fixtures, " : ""}${v} odds</button>`).join("")}</div>
    ${m?.say ? `<p class="note" style="margin:0 2px 14px">${esc(m.say)}</p>` : ""}
    ${o ? `<div class="total">${odd(o.tot)}</div><p class="note">${many(o.legs.length, "pick")}, each at a real bookmaker's price. Should land about ${o.P >= .095 ? Math.round(o.P * 10) + " times in 10" : `once in ${Math.round(1 / o.P)}`}.</p>
      <div class="gap">${o.legs.map(x => legRow(x.leg)).join("")}</div><div class="two gap"><button class="btn go" data-act="madelock">Lock it</button><button class="btn" data-act="madeshare">Share</button></div><button class="btn gap" data-act="madeadd">Change it first</button>` : ""}`; };
const ownT = () => { const ks = slip().filter(findLeg), legs = ks.map(withKey);
  return legs.length ? `<div class="total">${odd(total(legs))}</div><div class="gap">${legs.map(l => `<div class="row">${pair(l)}<span class="t"><b>${esc(said(l))}</b><small>${esc(shortName(l.home))} v ${esc(shortName(l.away))}</small></span><span class="end"><span class="odds">${odd(l.odds)}</span>${tag(l)}</span>${addBtn(l.key)}</div>`).join("")}</div>
    <div class="two gap"><button class="btn go" data-act="ownlock">Lock it</button><button class="btn" data-act="ownshare">Share</button></div><button class="btn warn gap" data-act="owndrop">Clear it</button>`
    : `<div class="empty"><b>Nothing picked yet</b>Tap + on any answer and it lands here.<button class="btn gap" data-go="today">See today's picks</button></div>`; };
const lockCard = x => { const legs = x.legs.map(nowLeg), s = overall(legs), done = legs.filter(l => st(l) === "win").length;
  return `<div class="panel"><div class="vs" style="margin:0;align-items:center"><div><div class="total" style="font-size:36px">${odd(total(legs.filter(l => st(l) !== "void")))}</div><span class="small">${fmt(x.at, {day: "numeric", month: "short"})}, ${hhmm(x.at)}. ${done} of ${legs.length} landed</span></div><span class="tag ${s}">${WORD[s]}</span></div>
    <div class="bar"><i style="width:${done / legs.length * 100}%;${s === "lose" ? "background:var(--lose)" : s === "win" ? "background:var(--win)" : ""}"></i></div>
    <div class="gap">${legs.map(legRow).join("")}</div>${s === "" || s === "in" ? `<button class="btn gap" data-act="lshare:${esc(x.id)}">Share</button>` : ""}</div>`; };
const mineT = () => { const a = locks().slice().reverse(), won = a.filter(x => overall(x.legs.map(nowLeg)) === "win").length, over = a.filter(x => ["win", "lose"].includes(overall(x.legs.map(nowLeg)))).length;
  return a.length ? `${over ? `<p class="lead">${won} of ${many(over, "finished slip")} landed.</p>` : ""}${a.slice(0, 40).map(lockCard).join("")}`
    : `<div class="empty"><b>No locked slips yet</b>Lock one and Blackbox follows every pick to the end.</div>`; };
function friendT() {
  const f = SL.friend, legs = f?.legs || [];
  return `<div class="panel"><b>A slip sent to you</b>${!f ? `<div class="scan s gap"></div>` : legs.length ? `<div class="total gap">${odd(total(legs))}</div><div class="gap">${legs.map(legRow).join("")}</div>
      ${f.date === boardDate() && legs.some(l => st(l) === "") ? `<button class="btn go gap" data-act="flock">Lock it as mine</button>` : ""}` : `<p class="note">This slip can't be read any more.</p>`}<button class="btn gap" data-act="fclose">Close</button></div>`;
}
async function openFriend() {
  const s = SLIPLINK; if (!T || !s || SL.friend) return;
  const b = s.keys && s.date !== boardDate() ? await boardOf(s.date) : null;
  SL.friend = {date: s.date, legs: (s.keys || []).map(k => ({...(b ? legIn(b, k) : findLeg(k)), key: k})).filter(l => l.home)}; render();
}
ACT.flock = () => { const k = SL.friend.legs.filter(l => st(l) === "").map(l => l.key); SLIPLINK = SL.friend = null; lockKeys(k, "From a friend"); };
ACT.fclose = () => { SLIPLINK = SL.friend = null; render(); };
VIEWS.slips = {render() {
  if (SLIPLINK) openFriend();
  const n = slip().length;
  return `<h1>Slips</h1>${SLIPLINK ? friendT() : ""}<div class="pills" style="margin-top:14px">${[["ask", "Ask for one"], ["own", "My picks" + (n ? " " + n : "")], ["mine", "Locked"], ["plan", "Money plan"]].map(([k, t]) => `<button data-act="stab:${k}" class="${SL.tab === k ? "on" : ""}">${t}</button>`).join("")}</div>
    ${{ask: askT, own: ownT, mine: mineT, plan: planT}[SL.tab]()}`;
}};
