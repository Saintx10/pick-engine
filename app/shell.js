// The frame, built once before any screen draws: the name, five places, the slip. No markup lives in index.html.
'use strict';
const PLACES = [["today", "Today"], ["matches", "Matches"], ["live", "Live"], ["build", "Slips"], ["finch", "Finch"]];
document.body.insertAdjacentHTML("beforeend", `<div class="app">
  <header class="top"><button class="word" data-go="today" aria-label="Blackbox, today"><i></i>Blackbox</button>
    <div class="r"><button class="livepill" id="livepill" data-go="live"><i></i><span>Live</span></button>
      <button class="orb" data-core aria-label="Settings and about"><i></i><i></i></button></div></header>
  <p class="offline" id="offline" role="status">You're offline. This is what was last loaded.</p>
  <main>${PLACES.map(([k], i) => `<section class="view ${i ? "" : "on"}" id="v-${k}"></section>`).join("")}</main></div>
<button class="slipcap" id="slipcap" data-go="build"><span id="slipw">My slip</span><b class="num" id="slipn"></b></button>
<nav class="dock" id="dock" aria-label="Main">${PLACES.map(([k, t], i) => `<button data-go="${k}" class="${i ? "" : "on"}">${t}${k === "live" ? `<i class="dot" id="livedot"></i>` : ""}</button>`).join("")}<i class="at" aria-hidden="true"></i></nav>`);
