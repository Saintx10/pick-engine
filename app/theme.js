// The look, all of it, set before the first paint. ORBIT (22 Dec 2026): a quiet room, one round instrument, one light
// that means "now". No cards, no boxes: space and hairlines hold things apart. Circles are the only shape.
'use strict';
const GROUND = {dark: "#141a21", light: "#eef1f2"};
(() => {
  const L = (() => { try { return localStorage; } catch { return {getItem() {}, setItem() {}}; } })(), d = document.documentElement;
  const t = L.getItem("bb-theme") || "system", light = t === "light" || (t === "system" && window.matchMedia?.("(prefers-color-scheme: light)").matches);
  d.dataset.theme = light ? "light" : "dark";
  d.dataset.signal = L.getItem("bb-signal") || "ember";
  document.querySelector('meta[name="theme-color"]').content = GROUND[d.dataset.theme];
  const css = document.createElement("style");
  css.textContent = `
@font-face{font-family:Jura;src:url(fonts/jura-latin.woff2) format("woff2");font-weight:300 700;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+2212}
@font-face{font-family:Jura;src:url(fonts/jura-latin-ext.woff2) format("woff2");font-weight:300 700;font-display:swap;unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+1E00-1E9F,U+20A0-20AB,U+20AD-20C0}
:root{--night:${GROUND.dark};--ink:#e8edf0;--dim:#93a0ab;--faint:#5d6974;--edge:#28323c;--glass:transparent;--glass2:#232d37;--win:#74dda0;--lose:#ff8a7d;--sig:#ffb45e;--sig-ink:#241400;
  --sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;--tall:Jura,var(--sans);--pad:22px;--ease:cubic-bezier(.2,.8,.2,1);color-scheme:dark}
:root[data-signal=ion]{--sig:#7fd0ff;--sig-ink:#04202f}:root[data-signal=aurora]{--sig:#b9e86a;--sig-ink:#162200}:root[data-signal=nova]{--sig:#d3b8ff;--sig-ink:#22103b}
:root[data-theme=light]{--night:${GROUND.light};--ink:#141a21;--dim:#59656f;--faint:#8e9aa4;--edge:#d2d9dd;--glass2:#dfe5e8;--win:#0a7441;--lose:#bd2b28;--sig:#9a4b00;--sig-ink:#fff;color-scheme:light}
:root[data-theme=light][data-signal=ion]{--sig:#0a639b}:root[data-theme=light][data-signal=aurora]{--sig:#3c6f00}:root[data-theme=light][data-signal=nova]{--sig:#6c40bd}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--night);color:var(--ink);font:16px/1.5 var(--sans);-webkit-text-size-adjust:100%;-webkit-tap-highlight-color:transparent}
body{min-height:100vh;overscroll-behavior-y:none}
button,input{font:inherit;color:inherit;background:none;border:0;outline:0;border-radius:0}
button{cursor:pointer;touch-action:manipulation;text-align:inherit}a{color:inherit}img{display:block}
:focus-visible{outline:2px solid var(--sig);outline-offset:4px;border-radius:4px}.x:focus-visible,.add:focus-visible,.btn:focus-visible{border-radius:99px;outline-offset:0}
noscript{display:block;padding:30vh 24px;text-align:center}
.num{font-variant-numeric:tabular-nums}.t{font:400 14px/1.35 var(--sans);color:var(--dim)}.t::first-letter{text-transform:uppercase}
.dim{color:var(--dim)}.sig{color:var(--sig)}.win{color:var(--win)}.lose{color:var(--lose)}

.app{max-width:600px;margin:0 auto;padding:env(safe-area-inset-top) var(--pad) calc(env(safe-area-inset-bottom) + 150px)}
.top{position:sticky;top:0;z-index:20;display:flex;align-items:center;justify-content:space-between;height:60px;margin:0 calc(-1*var(--pad));padding:0 var(--pad);background:var(--night)}
.word{display:inline-flex;align-items:center;gap:11px;min-height:44px;font:500 18px/1 var(--tall)}
.word i{width:14px;height:14px;border-radius:50%;border:1.5px solid var(--ink);box-shadow:inset 0 0 0 3px var(--night),inset 0 0 0 9px var(--sig)}
.top .r{display:flex;gap:4px;align-items:center}
.livepill{display:none;align-items:center;gap:8px;min-height:44px;padding:0 10px;color:var(--sig);font:600 15px/1 var(--sans)}.livepill.on{display:flex}
.livepill i,.dock .dot{width:7px;height:7px;border-radius:50%;background:var(--sig);animation:breathe 1.8s ease-in-out infinite}
@keyframes breathe{50%{opacity:.3}}
.orb{width:44px;height:44px;margin-right:-10px;display:grid;place-content:center;gap:7px}.orb i{display:block;width:20px;height:1.5px;background:var(--ink)}.orb i+i{width:13px}
.offline{display:none;padding:8px 0;color:var(--sig);font-size:14px}.offline.on{display:block}
h1{font:300 34px/1.1 var(--tall);margin:4px 0 20px}
.view>h1:not(.hi){position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.hi{font:400 15px/1.4 var(--sans);color:var(--dim);margin:0;text-align:center}.hi button{min-height:40px}
.view{display:none}.view.on{display:block}

.dock{position:fixed;left:0;right:0;bottom:0;z-index:30;display:flex;max-width:600px;margin:0 auto;padding:0 6px env(safe-area-inset-bottom);background:var(--night)}
.dock::before{content:"";position:absolute;left:50%;top:-28px;width:100vw;height:28px;transform:translateX(-50%);background:linear-gradient(transparent,var(--night));pointer-events:none}
.dock button{position:relative;flex:1;height:58px;font:500 15px/1 var(--sans);text-align:center;color:var(--dim);transition:color .2s}.dock button.on{color:var(--ink)}
.dock .at{position:absolute;top:8px;left:calc(6px + (100% - 12px)*(var(--i,0) + .5)/5);width:5px;height:5px;margin-left:-2.5px;border-radius:50%;background:var(--ink);transition:left .4s var(--ease)}
.dock .dot{position:absolute;top:16px;right:12%;display:none}.dock .dot.on{display:block}
.slipcap{position:fixed;left:50%;bottom:calc(env(safe-area-inset-bottom) + 68px);z-index:31;transform:translate(-50%,16px);opacity:0;visibility:hidden;display:flex;align-items:center;gap:16px;height:48px;padding:0 22px;border-radius:99px;
  background:var(--ink);color:var(--night);font:600 15px/1 var(--sans);white-space:nowrap;transition:transform .35s var(--ease),opacity .2s,visibility .2s}
.slipcap.on{transform:translate(-50%,0);opacity:1;visibility:visible}.slipcap b{font:600 20px/1 var(--tall)}

/* the instrument (orbit.js) */
.orbit{position:relative;width:min(100%,430px);aspect-ratio:1;margin:0 auto;touch-action:pan-y;user-select:none;-webkit-user-select:none;cursor:grab}.orbit.held{cursor:grabbing}
.orbit canvas{position:absolute;inset:0;width:100%;height:100%}
.orbit .node{position:absolute;left:50%;top:50%;width:64px;height:44px;margin:-22px 0 0 -32px;display:grid;place-items:center;border-radius:99px;will-change:transform}
.orbit .node .pair{padding:4px;border-radius:99px;background:var(--night)}.orbit .node .cr{width:27px;height:27px}.orbit .node .pair .cr+.cr{margin-left:-3px}
.orbit .node::after{content:"";position:absolute;left:50%;bottom:-3px;width:6px;height:6px;margin-left:-3px;border-radius:50%}
.orbit .node[aria-current=true]::after{opacity:0;animation:none!important}.orbit .node.win::after{background:var(--win)}.orbit .node.lose::after{background:var(--lose)}.orbit .node.live::after{background:var(--sig);animation:breathe 1.8s ease-in-out infinite}
.orbit .core{position:absolute;inset:21%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;border-radius:50%;text-align:center;cursor:pointer}
.orbit .core b{font:300 clamp(42px,13.5vw,60px)/1 var(--tall);font-variant-numeric:tabular-nums}.orbit .core .vsn{font:500 16px/1.3 var(--sans);max-width:200px;overflow-wrap:break-word}.orbit .core small{font:400 14px/1.3 var(--sans);color:var(--dim)}
.orbit .core small.sig{color:var(--sig)}
.orbit.load::before{content:"";position:absolute;inset:8%;border-radius:50%;border:1.5px solid transparent;border-top-color:var(--sig);animation:spin 1.6s linear infinite}
.reading{min-height:150px;padding:6px 0 10px;text-align:center}.reading .say{font:400 24px/1.25 var(--tall);margin:4px auto 0;max-width:20em;text-wrap:balance}
.reading .go2{display:flex;align-items:center;justify-content:center;gap:18px;margin-top:12px}.reading .odds{font-size:38px;font-weight:300}
.face{position:relative;width:min(100%,340px);aspect-ratio:1.32;margin:0 auto 6px}.face svg{position:absolute;left:12%;top:0;width:76%;overflow:visible}.face svg path{fill:none;stroke-width:2;stroke-linecap:round}
.face .cr{position:absolute;top:49%;transform:translateY(-50%)}.face .cr:first-of-type{left:0}.face .cr.r{right:0}
.face .mid{position:absolute;left:22%;right:22%;top:49%;transform:translateY(-50%);text-align:center}.face .mid b{display:block;font:300 48px/1 var(--tall);font-variant-numeric:tabular-nums}.face .mid span{display:block;margin-top:8px;font-size:14px;color:var(--dim)}.face .mid span.sig{color:var(--sig)}
.names{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-bottom:22px;font:500 17px/1.3 var(--sans)}.names span+span{text-align:right}

/* a match in a list */
.list{display:grid}
.mc{position:relative;padding:14px 0;border-bottom:1px solid var(--edge);cursor:pointer;touch-action:pan-y;transition:transform .25s var(--ease)}
.mc .top1{display:flex;gap:14px;width:100%}.mc .at{order:-1;flex:none;width:46px;padding-top:2px;font:400 15px/1.5 var(--sans);font-variant-numeric:tabular-nums;color:var(--dim)}.mc .at.sig{color:var(--sig)}
.mc .teams{flex:1;min-width:0;display:grid;gap:7px}
.tm{display:flex;align-items:center;gap:11px;min-width:0;font:500 16px/1.35 var(--sans)}.tm>span:nth-child(2){flex:1;min-width:0;overflow-wrap:break-word}.tm b{font:500 20px/1 var(--tall)}.tm.lost{color:var(--dim)}
.pk{display:flex;align-items:center;gap:12px;min-height:44px;margin:6px 0 -6px;padding-left:60px}
.pk .what{flex:1;min-width:0;font-size:15px;line-height:1.35;color:var(--dim)}.pk .what small{display:none}.pk .what small.own{display:block;font-size:13px}
.mc.held .pk .what{color:var(--ink)}
.flash{animation:flash 1.4s var(--ease)}@keyframes flash{25%{color:var(--sig)}}
.lg{display:inline-flex;align-items:center;gap:9px;min-width:0;font:400 14px/1.3 var(--sans);color:var(--dim)}.lg img{display:none}

/* plain parts */
.panel{padding:0!important}.panel+.panel{margin-top:22px;padding-top:22px!important;border-top:1px solid var(--edge)}
.row>.panel+.panel{margin-top:0;padding-top:0!important;border-top:0}
.cap{position:relative;display:flex;align-items:center;gap:14px;width:100%;min-height:60px;padding:12px 0;border-bottom:1px solid var(--edge);text-decoration:none}
.cap .mid{flex:1;min-width:0}.cap .end{display:flex;flex-direction:column;align-items:flex-end;gap:4px}.cap .mid,.line1,.cap .end .t{display:block}
.line1{font:500 16px/1.35 var(--sans);overflow-wrap:break-word}.line2{display:block;margin-top:2px;font-size:14px;line-height:1.4;color:var(--dim)}
.tk{display:flex;align-items:center;gap:14px;width:100%;min-height:64px;padding:12px 0;border-bottom:1px solid var(--edge)}.tk .body1{flex:1;min-width:0}.tk .body1 b{display:block;font:500 16px/1.3 var(--sans);margin-bottom:6px}.tk .stub{flex:none;display:flex;align-items:center;gap:12px}
.odds{font:500 21px/1.1 var(--tall);font-variant-numeric:tabular-nums}h2.odds{font-size:22px;font-weight:400}
.big{font:300 50px/1 var(--tall);font-variant-numeric:tabular-nums}
.sec{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin:40px 0 6px}.sec h2{font:400 22px/1.2 var(--tall)}
summary.sec{align-items:center;min-height:48px;margin:18px 0 0}summary.sec .lg{flex:1;font:400 20px/1.2 var(--tall);color:var(--ink)}
.st{flex:none;font:500 14px/1.2 var(--sans);color:var(--dim);white-space:nowrap}.st.win{color:var(--win)}.st.lose{color:var(--lose)}.st.live{color:var(--sig)}
.note,.empty{margin:14px 0;font-size:15px;color:var(--dim);max-width:34em}.empty{padding:8px 0}
.cr{flex:none;width:26px;height:26px;object-fit:contain}.cr.ph{display:inline-grid;place-items:center;border-radius:50%;background:var(--c,var(--glass2));color:var(--ci,var(--ink));font:600 14px/1 var(--tall)}
.cr.l{width:76px;height:76px;font-size:32px}.cr.s{width:22px;height:22px;font-size:12px}
.pair{display:flex;flex:none;gap:4px}.vs{display:inline-flex;align-items:center;gap:10px;min-width:0}

.btn{display:inline-flex;align-items:center;justify-content:center;min-height:50px;padding:0 20px;border-radius:99px;border:1px solid var(--faint);font:500 16px/1.1 var(--sans);text-align:center;text-decoration:none;transition:opacity .2s}
.btn.go{background:var(--ink);border-color:var(--ink);color:var(--night)}.btn.wide{width:100%}.btn:disabled{opacity:.4;cursor:default}.btn.warn{color:var(--lose);border-color:transparent}.btn:active,.add:active{opacity:.6}
.row{display:flex;gap:12px;align-items:center}.row.eq{align-items:stretch}.row>*{flex:1}.row>.btn{padding:0 8px}.row>.cr,.row>.pair,.row>.st,.row>.add,.row>.odds{flex:none}.row>.panel+.panel,.row>.cap+.cap{margin-top:0}
.add{flex:none;width:44px;height:44px;border-radius:50%;border:1px solid var(--faint);display:grid;place-items:center;font:300 25px/1 var(--sans);transition:background .2s,color .2s}
.add>span{display:block;margin-top:-2px;transition:transform .3s var(--ease)}.add.in{background:var(--ink);border-color:var(--ink);color:var(--night)}.add.in>span{transform:rotate(45deg)}
.mc .add,.cap .add{margin-right:-10px;border-color:transparent}.mc .add.in,.cap .add.in{margin-right:0}
.chips{display:flex;gap:22px;overflow-x:auto;scrollbar-width:none;margin:0 calc(-1*var(--pad));padding:0 var(--pad)}.chips::-webkit-scrollbar{display:none}
.chips button{flex:none;min-height:46px;font:400 15px/1 var(--sans);color:var(--dim);border-bottom:1.5px solid transparent}.chips button.on{color:var(--ink);border-color:var(--ink)}
.seg{display:flex;gap:24px;margin:6px 0 10px}.seg button{min-height:48px;font:300 27px/1 var(--tall);color:var(--dim);transition:color .2s;white-space:nowrap}.seg button.on{color:var(--ink);font-weight:500}
.sheet .seg button{font-size:20px}
.field{width:100%;height:56px;padding:0;border-bottom:1.5px solid var(--faint);font:300 24px/1 var(--tall);transition:border-color .2s}.field:focus{border-color:var(--sig)}.field:focus-visible{outline:0}.field::placeholder{color:var(--dim);opacity:1}
label.t{display:block;margin:20px 0 0}
details>summary{list-style:none;cursor:pointer}summary::-webkit-details-marker{display:none}
details.cap{display:block;min-height:0;padding:0}details.cap>summary{display:flex;align-items:center;gap:14px;min-height:58px;padding:9px 0}details.cap[open]{padding-bottom:16px}
details>summary::after{content:"+";flex:none;margin-left:auto;font:300 22px/1 var(--sans);color:var(--dim)}details[open]>summary::after{content:"−"}
.ring{position:relative;display:grid;place-items:center;margin:14px auto}.ring svg{position:absolute;inset:0;transform:rotate(-90deg)}.ring circle{fill:none;stroke-width:2;transition:stroke-dasharray .9s var(--ease)}
.ring .bg{stroke:var(--edge)}.ring .a-win{stroke:var(--win)}.ring .a-lose{stroke:var(--lose)}.ring .a-sig{stroke:var(--ink);stroke-width:4}.ring .in{text-align:center}

/* a page opens like an iris from where the finger was */
.sheet{position:fixed;inset:0;z-index:50}
.sheet .body{--in:max(var(--pad),calc(50vw - 300px));height:100%;overflow:auto;padding:0 var(--in) calc(env(safe-area-inset-bottom) + 40px);background:var(--night);overscroll-behavior:contain;
  clip-path:circle(0 at var(--x,50%) var(--y,50%));transition:clip-path .5s cubic-bezier(.5,0,.1,1),transform .3s var(--ease)}
.sheet.on .body{clip-path:circle(150vmax at var(--x,50%) var(--y,50%))}
.sheet .bar{position:sticky;top:0;z-index:3;height:calc(env(safe-area-inset-top) + 60px);margin:0 calc(-1*var(--in));background:var(--night);touch-action:none}
.sheet .x{position:absolute;right:calc(var(--in) - 10px);bottom:8px;width:44px;height:44px;display:grid;place-items:center;font:300 32px/1 var(--sans)}

.toast{position:fixed;left:50%;top:calc(env(safe-area-inset-top) + 10px);z-index:80;transform:translate(-50%,-100px);width:max-content;max-width:88vw;padding:12px 20px;border-radius:99px;background:var(--ink);color:var(--night);font:500 15px/1.3 var(--sans);transition:transform .35s var(--ease)}.toast.on{transform:translate(-50%,0)}
.scan{height:1px;margin:58px 0;background:linear-gradient(90deg,transparent,var(--sig),transparent) 0 0/40% 100% no-repeat var(--edge);animation:scan 1.5s linear infinite}
@keyframes scan{from{background-position:-70% 0}to{background-position:170% 0}}
.pull{position:fixed;left:50%;top:calc(env(safe-area-inset-top) + 12px);z-index:40;width:34px;height:34px;margin-left:-17px;border-radius:50%;border:1.5px solid var(--edge);border-top-color:var(--sig);background:var(--night);opacity:0}.pull.go{animation:spin .8s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}
.swipe{transition:none!important}
.hello{position:fixed;inset:0;z-index:70;display:flex;flex-direction:column;justify-content:center;gap:16px;padding:28px max(28px,calc(50vw - 210px));background:var(--night)}.hello h2{font:300 36px/1.15 var(--tall)}
::view-transition-old(root){animation:none}::view-transition-new(root){animation:.22s var(--ease) both fadein}@keyframes fadein{from{opacity:0}}
@media (min-width:900px){.app{max-width:640px}.dock{max-width:640px}.orbit{width:500px;max-width:100%}.orbit .core b{font-size:72px}}
@media (max-width:350px){:root{--pad:18px}.seg{gap:18px}.seg button{font-size:23px}.pk{padding-left:0}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}
`;
  document.head.appendChild(css);
})();
