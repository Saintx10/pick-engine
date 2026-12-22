// The frame, built once before any screen draws: the name, five labelled places, the slip.
'use strict';
const PLACES = [["today", "Home", '<path d="M4 11 12 4l8 7v9H4Z"/><path d="M9.5 20v-6h5v6"/>'], ["matches", "Matches", '<path d="M4 7h16M4 12h16M4 17h10"/>'], ["live", "Live", '<path d="M3 12h4l2.5-6 5 12 2.5-6h4"/>'],
  ["build", "Slips", '<path d="M5 3.5h14v17l-2.4-1.6-2.3 1.6-2.3-1.6-2.3 1.6-2.3-1.6L5 20.5Z"/><path d="M9 8.5h6M9 12.5h6"/>'], ["finch", "Finch", '<path d="M4 20h16M6.5 16v-5M12 16V5M17.5 16V8.5"/>']];
document.body.insertAdjacentHTML("beforeend", `<div class="app">
  <header class="top"><button class="word" data-go="today" aria-label="Blackbox, home"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 0a12 12 0 0 1 12 12H12Z" fill="#ffd84a"/><path d="M0 12A12 12 0 0 1 12 0v12Z" fill="#6a5cff"/><circle cx="6" cy="18" r="6" fill="#ff6b5e"/><path d="M12 12h12v12Z" fill="currentColor"/></svg>Blackbox</button>
    <div class="r"><button class="livepill" id="livepill" data-go="live"><i></i><span>Live</span></button><button class="orb" data-core>Settings</button></div></header>
  <p class="offline" id="offline" role="status">You're offline. This is what was last loaded.</p>
  <main>${PLACES.map(([k], i) => `<section class="view ${i ? "" : "on"}" id="v-${k}"></section>`).join("")}</main></div>
<button class="slipcap" id="slipcap" data-act="toslip"><span><span id="slipw">Your slip</span><b class="num" id="slipn"></b></span><em>Open</em></button>
<nav class="dock" id="dock" aria-label="Main">${PLACES.map(([k, t, p], i) => `<button data-go="${k}" class="${i ? "" : "on"}"><svg viewBox="0 0 24 24" aria-hidden="true">${p}</svg><span>${t}</span>${k === "live" ? `<i class="dot" id="livedot"></i>` : ""}</button>`).join("")}</nav>`);
