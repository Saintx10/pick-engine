// The look, all of it, set before the first paint. POSTER (22 Dec 2026): a clear, labelled app on a plain ground; the
// abstract match posters (art.js) are the only decoration. White by day, deep violet by night, one accent for actions.
'use strict';
const GROUND = {dark: "#17133a", light: "#ffffff"};
(() => {
  const L = (() => { try { return localStorage; } catch { return {getItem() {}, setItem() {}}; } })(), d = document.documentElement;
  const t = L.getItem("bb-theme") || "system", light = t === "light" || (t === "system" && window.matchMedia?.("(prefers-color-scheme: light)").matches), sg = L.getItem("bb-signal");
  d.dataset.theme = light ? "light" : "dark"; d.dataset.signal = ["ember", "aurora", "nova"].includes(sg) ? sg : "house";
  document.querySelector('meta[name="theme-color"]').content = GROUND[d.dataset.theme];
  const css = document.createElement("style");
  css.textContent = `
@font-face{font-family:Grotesk;src:url(fonts/grotesk-latin.woff2) format("woff2");font-weight:400 900;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+2212}
@font-face{font-family:Grotesk;src:url(fonts/grotesk-latin-ext.woff2) format("woff2");font-weight:400 900;font-display:swap;unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+1E00-1E9F,U+20A0-20AB,U+20AD-20C0}
:root{--night:${GROUND.dark};--glass:#231e50;--glass2:#352e6e;--edge:#3a3376;--ink:#f7f5ff;--dim:#bdb6e4;--faint:#8b83c0;--win:#66e3a4;--lose:#ff959a;--sig:#ffd84a;--sig-ink:#1c1600;
  --sans:Grotesk,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;--tall:var(--sans);--pad:18px;--ease:cubic-bezier(.2,.8,.2,1);color-scheme:dark}
:root[data-signal=ember]{--sig:#ffa45c;--sig-ink:#271000}:root[data-signal=aurora]{--sig:#6fe7d2;--sig-ink:#00231d}:root[data-signal=nova]{--sig:#f3b0ff;--sig-ink:#2c0636}
:root[data-theme=light]{--night:${GROUND.light};--glass:#f4f2fa;--glass2:#e5e1f2;--edge:#e2deee;--ink:#15112c;--dim:#625c80;--faint:#918bb0;--win:#0a7646;--lose:#c8243a;--sig:#3b2ee0;--sig-ink:#fff;color-scheme:light}
:root[data-theme=light][data-signal=ember]{--sig:#b93c06}:root[data-theme=light][data-signal=aurora]{--sig:#0b6e64}:root[data-theme=light][data-signal=nova]{--sig:#9a1aa8}
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:var(--night);color:var(--ink);font:16px/1.45 var(--sans);-webkit-text-size-adjust:100%;-webkit-tap-highlight-color:transparent}
body{min-height:100vh;overscroll-behavior-y:none}
button,input{font:inherit;color:inherit;background:none;border:0;outline:0;border-radius:0}button{cursor:pointer;touch-action:manipulation;text-align:inherit}a{color:inherit}img,svg{display:block}
:focus-visible{outline:3px solid var(--sig);outline-offset:2px;border-radius:10px}
noscript{display:block;padding:30vh 24px;text-align:center}
.t{font:500 14px/1.35 var(--sans);color:var(--dim)}.t::first-letter{text-transform:uppercase}
.dim{color:var(--dim)}.sig{color:var(--sig)}.win{color:var(--win)}.lose{color:var(--lose)}

.app{max-width:600px;margin:0 auto;padding:env(safe-area-inset-top) var(--pad) calc(env(safe-area-inset-bottom) + 170px)}
.top{position:sticky;top:0;z-index:20;display:flex;align-items:center;justify-content:space-between;height:62px;margin:0 calc(-1*var(--pad));padding:0 var(--pad);background:var(--night)}
.word{display:inline-flex;align-items:center;gap:10px;min-height:44px;font:800 21px/1 var(--sans);letter-spacing:-.02em}.word svg{width:26px;height:26px}
.top .r{display:flex;gap:6px;align-items:center}
.livepill{display:none;align-items:center;gap:7px;height:38px;padding:0 13px;border-radius:12px;background:var(--lose);color:var(--night);font:700 15px/1 var(--sans);white-space:nowrap}.livepill.on{display:flex}
.livepill i{width:8px;height:8px;border-radius:50%;background:currentColor;animation:breathe 1.8s ease-in-out infinite}@keyframes breathe{50%{opacity:.3}}
.orb{min-height:44px;padding:0 0 0 10px;font:600 15px/1 var(--sans);color:var(--dim)}
.offline{display:none;padding:11px 14px;margin-bottom:12px;border-radius:12px;background:var(--glass2);font-size:15px}.offline.on{display:block}
h1{font:800 30px/1.12 var(--sans);letter-spacing:-.025em;margin:6px 0 16px}h1 button{min-height:44px}
.view{display:none}.view.on{display:block}

.dock{position:fixed;left:0;right:0;bottom:0;z-index:30;display:flex;justify-content:center;padding:6px 6px calc(env(safe-area-inset-bottom) + 6px);background:var(--night);border-top:1px solid var(--edge)}
.dock button{position:relative;flex:1;max-width:120px;height:54px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:5px;color:var(--dim)}
.dock svg{width:24px;height:24px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}.dock span{font:600 12.5px/1 var(--sans)}.dock button.on{color:var(--sig)}
.dock .dot{position:absolute;top:4px;left:calc(50% + 11px);width:9px;height:9px;border-radius:50%;background:var(--lose);display:none}.dock .dot.on{display:block}
.slipcap{position:fixed;left:50%;bottom:calc(env(safe-area-inset-bottom) + 76px);z-index:29;width:min(calc(100vw - 24px),576px);transform:translate(-50%,24px);opacity:0;visibility:hidden;display:flex;align-items:center;justify-content:space-between;padding:9px 9px 9px 18px;border-radius:18px;
  background:var(--ink);color:var(--night);box-shadow:0 10px 30px rgba(10,6,40,.3);transition:transform .35s var(--ease),opacity .2s,visibility .2s}
.slipcap.on{transform:translate(-50%,0);opacity:1;visibility:visible}.slipcap>span>span{display:block;font:500 14px/1.2 var(--sans);opacity:.75}.slipcap b{font:800 23px/1.1 var(--sans)}.slipcap em{padding:15px 22px;border-radius:12px;background:var(--night);color:var(--ink);font:700 16px/1 var(--sans)}

/* posters */
.art{position:absolute;inset:0;width:100%;height:100%}
.live .art .m{animation:float 7s ease-in-out infinite alternate}@keyframes float{to{transform:translate(14px,18px)}}
.disc{position:relative;display:grid;place-items:center;border-radius:50%;background:#fff;flex:none}
.poster{overflow:hidden;border-radius:24px;background:var(--glass);cursor:pointer}
.pic{position:relative;display:flex;align-items:center;justify-content:space-around;height:200px;overflow:hidden}.pic .disc{width:112px;height:112px}.pic .cr{width:80px;height:80px;font-size:34px}
.poster .txt{padding:18px 18px 16px}.poster h2{font:800 25px/1.14 var(--sans);letter-spacing:-.02em;text-wrap:balance}.poster .when{display:flex;justify-content:space-between;gap:10px;margin-bottom:8px;font:600 15px/1.3 var(--sans);color:var(--dim)}.poster .when b{display:inline-block;min-width:3.7em;text-align:right;color:var(--ink)}.poster .when .sig,.mc .at.sig{color:var(--lose)!important}
.poster .do{display:flex;align-items:center;gap:14px;margin-top:16px;padding-top:15px;border-top:1px solid var(--edge)}.poster .do p{flex:1;min-width:0;font:600 17px/1.3 var(--sans)}.poster .do p span{display:block;font:500 14px/1.3 var(--sans);color:var(--dim)}
.minis{display:flex;gap:12px;overflow-x:auto;scrollbar-width:none;margin:0 calc(-1*var(--pad));padding:0 var(--pad) 4px;scroll-snap-type:x proximity;scroll-padding:var(--pad)}.minis::-webkit-scrollbar{display:none}
.mini{flex:none;display:flex;flex-direction:column;justify-content:flex-start;width:158px;overflow:hidden;border-radius:18px;background:var(--glass);scroll-snap-align:start}.mini .pic{flex:none;height:104px;justify-content:center;gap:10px}.mini .disc{width:56px;height:56px}.mini .cr{width:38px;height:38px;font-size:18px}
.mini .txt{display:block;padding:12px 13px 14px}.mini .txt b{display:block;font:700 15px/1.25 var(--sans)}.mini .txt span{display:block;margin-top:6px;font:500 14px/1.3 var(--sans);color:var(--dim)}
.head{margin:0 calc(-1*var(--in)) 20px}.head .pic{height:230px}.sides{display:grid;grid-template-columns:1fr auto 1fr;align-items:start;gap:12px;padding:16px var(--in) 0;text-align:center}.sides p{font:700 17px/1.2 var(--sans);padding-top:5px;overflow-wrap:break-word}.sides .mid b{display:block;font:800 34px/1 var(--sans);letter-spacing:-.02em;white-space:nowrap}.sides .mid span{display:block;margin-top:5px;font:600 14px/1.2 var(--sans);color:var(--dim)}.sides .mid span.sig{color:var(--lose)}

/* four ways on from home */
.ways{display:grid;grid-template-columns:1fr 1fr;gap:10px}.ways button{position:relative;overflow:hidden;min-height:104px;padding:14px 15px;border-radius:18px;background:var(--glass);display:flex;flex-direction:column;justify-content:flex-end}
.ways b{font:700 17px/1.2 var(--sans)}.ways span{font:500 14px/1.3 var(--sans);color:var(--dim)}.ways svg{position:absolute;right:0;top:0;width:62px;height:62px}

/* a match in a list */
.strip{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;margin:0 calc(-1*var(--pad));padding:0 var(--pad) 6px}.strip::-webkit-scrollbar{display:none}
.strip button{flex:none;min-width:70px;min-height:58px;padding:8px 12px;border-radius:14px;text-align:center;font:500 14px/1.25 var(--sans);color:var(--dim)}.strip b{display:block;font:800 18px/1.2 var(--sans);color:var(--ink)}.strip .on,.strip .on b{background:var(--ink);color:var(--night)}
.list{display:grid}
.mc{display:flex;align-items:center;gap:12px;padding:14px 0;border-bottom:1px solid var(--edge);cursor:pointer;touch-action:pan-y;transition:transform .25s var(--ease)}
.mc .top1{flex:1;min-width:0;display:flex;align-items:center;gap:12px}.mc .at{flex:none;width:44px;font:600 14px/1.3 var(--sans);color:var(--dim)}
.mc .teams{flex:1;min-width:0;display:grid;gap:7px}.tm{display:flex;align-items:center;gap:10px;min-width:0;font:600 16px/1.25 var(--sans)}.tm>span:nth-child(2){flex:1;min-width:0;overflow-wrap:break-word}.tm b{font:800 18px/1 var(--sans)}.tm.lost{color:var(--dim)}
.mc .what{font:500 14.5px/1.35 var(--sans);color:var(--dim)}.mc .end1{flex:none;min-width:70px;display:flex;flex-direction:column;align-items:center;gap:5px}.mc .none{font-size:14px;color:var(--faint)}
.ob{min-width:70px;height:50px;padding:0 12px;border-radius:13px;background:color-mix(in srgb,var(--sig) 15%,var(--night));color:var(--sig);font:800 18px/1 var(--sans);text-align:center;white-space:nowrap;transition:background .2s,color .2s}.ob.in{background:var(--sig);color:var(--sig-ink)}
.poster .ob{height:56px;padding:0 20px;background:var(--sig);color:var(--sig-ink)}.poster .ob.in{background:var(--ink);color:var(--night)}
.flash{animation:flash 1.4s var(--ease)}@keyframes flash{25%{background:color-mix(in srgb,var(--sig) 20%,var(--night))}}
.lg{display:inline-flex;align-items:center;gap:10px;min-width:0}.lg img{flex:none;width:26px;height:26px;padding:3px;border-radius:7px;background:#fff;object-fit:contain}

/* parts */
.panel{background:var(--glass);border-radius:20px;padding:18px}.panel+.panel{margin-top:12px}.row>.panel+.panel{margin-top:0}
.cap{position:relative;display:flex;align-items:center;gap:12px;width:100%;min-height:62px;padding:12px 14px;border-radius:16px;background:var(--glass);text-decoration:none}.cap+.cap{margin-top:8px}
.panel .cap{background:none;border-radius:0;padding:12px 0;border-top:1px solid var(--edge)}.panel .cap+.cap{margin:0}
.cap .mid{flex:1;min-width:0}.cap .end{display:flex;flex-direction:column;align-items:flex-end;gap:5px}.cap .mid,.line1,.cap .end .t{display:block}
.line1{font:600 16px/1.32 var(--sans);overflow-wrap:break-word}.line2{display:block;margin-top:2px;font-size:14.5px;line-height:1.35;color:var(--dim)}
.tk{display:flex;align-items:center;gap:12px;width:100%;min-height:66px;padding:14px 16px;border-radius:16px;background:var(--glass)}.tk+.tk{margin-top:8px}.tk .body1{flex:1;min-width:0}.tk .body1 b{display:block;font:700 17px/1.2 var(--sans);margin-bottom:8px}.tk .stub{flex:none;display:flex;flex-direction:column;align-items:flex-end;gap:6px}
.odds{font:800 20px/1.1 var(--sans)}h2.odds{font-size:21px;letter-spacing:-.015em}.big{font:800 44px/1 var(--sans);letter-spacing:-.03em}
.sec{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin:32px 0 12px}.sec h2{font:800 22px/1.15 var(--sans);letter-spacing:-.02em}.sec button{min-height:44px;font:600 15px/1 var(--sans);color:var(--sig)}
summary.sec{align-items:center;min-height:50px;margin:16px 0 0}summary.sec .lg{flex:1;font:700 17px/1.2 var(--sans)}
.st{flex:none;font:700 13.5px/1.2 var(--sans);color:var(--dim);white-space:nowrap}.st.win{color:var(--win)}.st.lose{color:var(--lose)}.st.live{color:var(--lose)}
.note{margin:12px 0;font-size:15px;color:var(--dim)}.empty{padding:20px 18px;border-radius:16px;background:var(--glass);color:var(--dim)}
.cr{flex:none;width:26px;height:26px;object-fit:contain}.cr.ph{display:inline-grid;place-items:center;border-radius:50%;background:var(--c,var(--glass2));color:var(--ci,var(--ink));font:800 14px/1 var(--sans)}.cr.s{width:22px;height:22px;font-size:12px}
.pair{display:flex;flex:none;gap:4px}.vs{display:inline-flex;align-items:center;gap:10px;min-width:0}
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:52px;padding:0 20px;border-radius:14px;background:var(--glass2);font:700 16px/1.1 var(--sans);text-align:center;text-decoration:none}.btn.go{background:var(--sig);color:var(--sig-ink)}.btn.wide{width:100%}.btn:disabled{opacity:.45;cursor:default}.btn.warn{background:none;color:var(--lose)}
.btn:active,.add:active,.ob:active,.ways button:active,.mini:active{opacity:.65}
.row{display:flex;gap:10px;align-items:center}.row.eq{align-items:stretch}.row>*{flex:1}.row>.btn{padding:0 8px}.row>.cr,.row>.pair,.row>.st,.row>.add,.row>.odds{flex:none}.row>.cap+.cap{margin-top:0}
.add{flex:none;width:46px;height:46px;border-radius:13px;background:var(--glass2);display:grid;place-items:center;font:500 26px/1 var(--sans)}.add>span{display:block;margin-top:-3px;transition:transform .3s var(--ease)}.add.in{background:var(--sig);color:var(--sig-ink)}.add.in>span{transform:rotate(45deg)}
.chips{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;margin:0 calc(-1*var(--pad));padding:2px var(--pad) 6px}.chips::-webkit-scrollbar{display:none}.panel .chips{margin:0 -18px;padding:2px 18px 4px}
.chips button{flex:none;min-height:44px;padding:0 16px;border-radius:13px;background:var(--glass);font:600 15px/1 var(--sans)}.panel .chips button{background:var(--glass2)}.chips button.on,.panel .chips button.on{background:var(--ink);color:var(--night)}
.seg{display:flex;padding:4px;margin-bottom:16px;border-radius:16px;background:var(--glass)}.seg button{flex:1;min-height:46px;border-radius:12px;font:700 16px/1 var(--sans);text-align:center;color:var(--dim)}.seg button.on{background:var(--ink);color:var(--night)}
.field{width:100%;height:58px;padding:0 16px;border-radius:14px;background:var(--glass);border:2px solid transparent;font:700 20px/1 var(--sans);transition:border-color .2s}.panel .field{background:var(--night)}.field:focus{border-color:var(--sig)}.field:focus-visible{outline:0}.field::placeholder{color:var(--faint);opacity:1;font-weight:500}
label.t{display:block;margin:16px 0 7px}
details>summary{list-style:none;cursor:pointer}summary::-webkit-details-marker{display:none}
details.cap{display:block;min-height:0;padding:0 16px}details.cap>summary{display:flex;align-items:center;gap:12px;min-height:58px;padding:9px 0}details.cap[open]{padding-bottom:16px}.panel details.cap{padding:0}
details>summary::after{content:"";flex:none;width:9px;height:9px;margin:-5px 4px 0 auto;border:solid var(--dim);border-width:0 2.5px 2.5px 0;transform:rotate(45deg);transition:transform .2s}details[open]>summary::after{transform:translateY(5px) rotate(225deg)}
.ring{position:relative;display:grid;place-items:center;margin:14px auto}.ring svg{position:absolute;inset:0;transform:rotate(-90deg)}.ring circle{fill:none;stroke-width:14;transition:stroke-dasharray .9s var(--ease)}.ring .bg{stroke:var(--glass2)}.ring .a-win{stroke:var(--win)}.ring .a-lose{stroke:var(--lose)}.ring .a-sig{stroke:var(--sig)}.ring .in{text-align:center}

.sheet{position:fixed;inset:0;z-index:50;background:transparent;transition:background .3s}.sheet.on{background:rgba(10,6,40,.55)}
.sheet .body{--in:max(var(--pad),calc(50vw - 300px));height:100%;overflow:auto;padding:0 var(--in) calc(env(safe-area-inset-bottom) + 40px);background:var(--night);overscroll-behavior:contain;transform:translateY(100%);transition:transform .36s var(--ease)}.sheet.on .body{transform:none}
.sheet .bar{position:sticky;top:0;z-index:3;display:flex;align-items:flex-end;height:calc(env(safe-area-inset-top) + 58px);margin:0 calc(-1*var(--in));padding:0 var(--in) 6px;background:var(--night);touch-action:none}
.sheet .x{display:flex;align-items:center;gap:10px;min-height:46px;padding-right:20px;font:700 17px/1 var(--sans)}.sheet .x::before{content:"";width:11px;height:11px;margin-left:4px;border:solid currentColor;border-width:0 0 2.5px 2.5px;transform:rotate(45deg)}
.toast{position:fixed;left:50%;top:calc(env(safe-area-inset-top) + 10px);z-index:80;transform:translate(-50%,-100px);width:max-content;max-width:88vw;padding:14px 20px;border-radius:14px;background:var(--ink);color:var(--night);font:600 15px/1.3 var(--sans);transition:transform .35s var(--ease)}.toast.on{transform:none;transform:translate(-50%,0)}
.scan{height:96px;border-radius:18px;background:linear-gradient(100deg,transparent 35%,var(--glass2) 50%,transparent 65%) 0 0/200% 100% var(--glass);animation:scan 1.5s linear infinite}.scan+.scan{margin-top:10px}@keyframes scan{from{background-position:150% 0}to{background-position:-50% 0}}
.pull{position:fixed;left:50%;top:calc(env(safe-area-inset-top) + 12px);z-index:40;width:36px;height:36px;margin-left:-18px;border-radius:50%;border:4px solid var(--glass2);border-top-color:var(--sig);background:var(--night);opacity:0}.pull.go{animation:spin .8s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}
.swipe{transition:none!important}
.hello{position:fixed;inset:0;z-index:70;display:flex;flex-direction:column;justify-content:center;gap:14px;padding:28px max(28px,calc(50vw - 210px));background:var(--night)}.hello h2{font:800 36px/1.08 var(--sans);letter-spacing:-.03em}
::view-transition-old(root){animation:none}::view-transition-new(root){animation:.16s var(--ease) both fadein}@keyframes fadein{from{opacity:.2}}
@media (min-width:900px){.app{max-width:760px}.pic{height:280px}.poster .do{max-width:none}.ways{grid-template-columns:repeat(4,1fr)}.sheet .body{--in:max(var(--pad),calc(50vw - 340px))}.head .pic{height:300px;border-radius:0}}
@media (max-width:350px){:root{--pad:14px}.poster .pic .disc,.head .pic .disc{width:96px;height:96px}.poster .pic .cr,.head .pic .cr{width:68px;height:68px}.word{font-size:18px;gap:7px}.livepill{padding:0 9px}.dock span{font-size:12px}.mc .at{width:40px}.mc,.mc .top1{gap:9px}.ob,.mc .end1{min-width:62px}}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}
`;
  document.head.appendChild(css);
})();
