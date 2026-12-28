/* DASH_POLISH_PATCH: a cleaner, more "Iron Man" dashboard. Additive only: every old element id stays.
   - short boot animation (click or any key skips it)
   - chat as bubbles (you / J.A.R.V.I.S.) with the last few exchanges kept
   - activity pill under the robot ("LISTENING", "THINKING"...) + current mode
   - toast when a mode turns on / off (modes still change by VOICE only - nothing here is clickable)
   - "SESSION LOG" instead of the random numbers box
   - date in the header, calmer fake window buttons, side panels no longer cut off at the screen edge
   Performance: no animation loops of its own - only CSS animations and change events. */
(() => {
  const $ = id => document.getElementById(id);
  const css = `
/* ---- panels: glass + a slow light sweep over the headers ---- */
.pnl{backdrop-filter:none;background:linear-gradient(180deg,rgba(var(--deep3),.62),rgba(4,9,17,.92))}
.ph{position:relative;overflow:hidden;text-shadow:0 0 8px rgba(var(--rgb),.55)}
.ph::after{content:"";position:absolute;top:0;bottom:0;left:-40%;width:35%;pointer-events:none;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.10),transparent);animation:dpSweep 7s linear infinite}
.pnl:nth-child(2) .ph::after{animation-delay:-2.3s}.pnl:nth-child(3) .ph::after{animation-delay:-4.6s}
@keyframes dpSweep{to{transform:translateX(420%)}}
.ctl{opacity:.28;letter-spacing:.3em}
html.d3 #app{padding-left:2.6vw;padding-right:2.6vw}
html.d3 #l{transform:rotateY(22deg) translateZ(8px)}
html.d3 #r{transform:rotateY(-22deg) translateZ(8px)}
#hd .line .dpDate{color:var(--dim)}

/* ---- boot ---- */
#dpBoot{position:fixed;inset:0;z-index:9999;background:radial-gradient(circle at 50% 46%,#071a26 0,#02060c 62%);display:grid;place-items:center;
  animation:dpBootOut .45s ease 1.25s forwards;cursor:pointer}
#dpBoot.skip{animation:dpBootOut .25s ease forwards}
@keyframes dpBootOut{to{opacity:0;visibility:hidden}}
#dpBoot .core{position:relative;width:min(34vh,30vw);aspect-ratio:1;display:grid;place-items:center}
#dpBoot .rg{position:absolute;inset:0;border-radius:50%;border:2px solid transparent;border-top-color:#4fe3ff;border-left-color:rgba(79,227,255,.35);
  animation:dpSpin 1.1s linear infinite;filter:drop-shadow(0 0 6px #4fe3ff)}
#dpBoot .rg.b{inset:12%;border-top-color:var(--red);border-right-color:rgba(var(--rgb),.4);border-left-color:transparent;animation-duration:.8s;animation-direction:reverse;filter:drop-shadow(0 0 6px var(--red))}
#dpBoot .rg.c{inset:26%;border:1px dashed rgba(79,227,255,.5);animation-duration:3s}
@keyframes dpSpin{to{transform:rotate(360deg)}}
#dpBoot h2{margin:0;font:700 clamp(18px,2.2vw,34px) var(--head);letter-spacing:.3em;color:#4fe3ff;text-shadow:0 0 14px rgba(79,227,255,.9);
  clip-path:inset(0 100% 0 0);animation:dpType .6s steps(12) .15s forwards;padding-left:.3em}
@keyframes dpType{to{clip-path:inset(0 0 0 0)}}
#dpBoot .sub{position:absolute;bottom:-9vh;left:50%;transform:translateX(-50%);width:28vw;min-width:220px;text-align:center;
  font:600 clamp(9px,.75vw,12px) var(--head);letter-spacing:.2em;color:var(--dim)}
#dpBoot .bar{height:3px;margin-top:1vh;background:rgba(79,227,255,.15);overflow:hidden}
#dpBoot .bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,var(--red),#4fe3ff);box-shadow:0 0 8px #4fe3ff;animation:dpFill 1.1s ease-out .1s forwards}
@keyframes dpFill{to{width:100%}}

/* ---- chat bubbles ---- */
.chat > #you,.chat > div:not(#dpLog){display:none}
#dpLog{height:100%;overflow-y:auto;display:flex;flex-direction:column;gap:.25vh;padding-right:.3vw;scrollbar-width:thin;scrollbar-color:rgba(var(--rgb),.6) transparent}
.dpB{max-width:92%;padding:.15vh .6vw;border-radius:5px;line-height:1.2;animation:dpIn .25s ease-out;word-wrap:break-word}
.dpB small{display:inline;font:700 clamp(7px,.52vw,10px) var(--head);letter-spacing:.12em;opacity:.8;margin-right:.5vw}
.dpB small i{font-style:normal;margin-left:.4vw;opacity:.6;letter-spacing:0}
.dpU{align-self:flex-end;background:rgba(79,227,255,.10);border:1px solid rgba(79,227,255,.45);color:var(--ink);border-bottom-right-radius:1px}
.dpU small{color:#4fe3ff}
.dpJ{align-self:flex-start;background:linear-gradient(90deg,rgba(var(--rgb),.18),rgba(var(--rgb),.05));border:1px solid rgba(var(--rgb),.55);border-bottom-left-radius:1px}
.dpJ small{color:var(--red3)}
@keyframes dpIn{from{opacity:0;transform:translateY(6px)}}

/* ---- activity pill ---- */
#dpAct{position:absolute;left:50%;top:5vh;transform:translateX(-50%);z-index:6;display:flex;align-items:center;gap:.6vw;white-space:nowrap;
  padding:.35vh 1vw;border:1px solid rgba(var(--rgb),.7);border-radius:20px;background:rgba(3,10,18,.78);
  font:700 clamp(8px,.62vw,11px) var(--head);letter-spacing:.14em;box-shadow:0 0 12px rgba(var(--rgb),.3);pointer-events:none}
#dpAct .dot{width:8px;height:8px;border-radius:50%;background:#26d35a;box-shadow:0 0 8px #26d35a;animation:dpPulse 1.6s ease-in-out infinite}
#dpAct.busy .dot{background:#ffc83d;box-shadow:0 0 8px #ffc83d;animation-duration:.6s}
#dpAct.err .dot{background:#ff3b3b;box-shadow:0 0 8px #ff3b3b}
#dpAct .mode{color:var(--red3);border-left:1px solid rgba(var(--rgb),.5);padding-left:.6vw}
@keyframes dpPulse{50%{opacity:.35;transform:scale(.75)}}

/* ---- toast ---- */
#dpToast{position:fixed;top:22vh;left:50%;transform:translate(-50%,-12px);z-index:300;opacity:0;pointer-events:none;
  padding:.8vh 1.6vw;border:1.5px solid var(--red);background:rgba(var(--deep2),.85);color:#fff;
  font:700 clamp(10px,.85vw,15px) var(--head);letter-spacing:.18em;box-shadow:0 0 24px rgba(var(--rgb),.55);
  clip-path:polygon(4% 0,96% 0,100% 50%,96% 100%,4% 100%,0 50%);transition:opacity .3s,transform .3s}
#dpToast.on{opacity:1;transform:translate(-50%,0)}

/* ---- session log (old random numbers box) ---- */
#crypto{margin-top:3.2vh;border-color:rgba(var(--rgb),.45);background:linear-gradient(180deg,rgba(var(--deep3),.5),rgba(3,10,18,.85));font:600 clamp(8px,.62vw,11px) var(--body)}
#crypto #hex{display:none}
#dpSess{display:flex;flex-direction:column;gap:.25vh;color:var(--ink)}
#dpSess div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;animation:dpIn .25s ease-out}
#dpSess b{display:inline;color:var(--red3);font:700 1em var(--body);margin:0 .4vw 0 0;letter-spacing:0}
`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  /* ---------- boot ---------- */
  const boot = document.createElement("div");
  boot.id = "dpBoot";
  boot.innerHTML = '<div class="core"><div class="rg"></div><div class="rg b"></div><div class="rg c"></div><h2>J.A.R.V.I.S.</h2>' +
    '<div class="sub">SR-OS // SYSTEMS ONLINE<div class="bar"><i></i></div></div></div>';
  document.body.appendChild(boot);
  const endBoot = () => { boot.classList.add("skip"); setTimeout(() => boot.remove(), 300); removeEventListener("keydown", endBoot, true); };
  boot.addEventListener("click", endBoot);
  setTimeout(() => { if (boot.isConnected) endBoot(); }, 2200);   // safety: never stays, even if animations are paused
  addEventListener("keydown", endBoot, true);
  boot.addEventListener("animationend", e => { if (e.target === boot) { boot.remove(); removeEventListener("keydown", endBoot, true); } });

  const hhmm = () => new Date().toLocaleTimeString("en-GB", {hour: "2-digit", minute: "2-digit"});

  /* ---------- header date ---------- */
  const clock = $("clock");
  if (clock) {
    const d = document.createElement("span"); d.className = "dpDate";
    clock.after(d);
    const upd = () => { d.textContent = " · " + new Date().toLocaleDateString("en-GB", {weekday: "short", day: "2-digit", month: "short"}).toUpperCase(); };
    upd(); setInterval(upd, 60000);
  }

  /* ---------- session log ---------- */
  const crypto = $("crypto"), sess = document.createElement("div");
  sess.id = "dpSess";
  if (crypto) { const t = crypto.querySelector("b"); if (t) t.textContent = "SESSION LOG"; crypto.appendChild(sess); }
  function logLine(text) {
    if (!crypto) return;
    const el = document.createElement("div");
    el.innerHTML = "<b></b><span></span>";
    el.firstChild.textContent = hhmm(); el.lastChild.textContent = text; el.title = text;
    sess.appendChild(el);
    while (sess.children.length > 6) sess.firstChild.remove();
  }
  logLine("Dashboard online");

  /* ---------- toast ---------- */
  const toast = document.createElement("div"); toast.id = "dpToast"; document.body.appendChild(toast);
  let tt = 0;
  function showToast(text) { toast.textContent = text; toast.classList.add("on"); clearTimeout(tt); tt = setTimeout(() => toast.classList.remove("on"), 2600); }

  /* ---------- chat bubbles ---------- */
  const chat = document.querySelector(".chat"), you = $("you"), msg = $("msg");
  const log = document.createElement("div"); log.id = "dpLog";
  if (chat) chat.appendChild(log);
  let lastYou = "", lastMsg = "";
  function bubble(kind, who, text) {
    const b = document.createElement("div");
    b.className = "dpB " + kind;
    b.innerHTML = "<small></small><span></span>";
    b.firstChild.textContent = who; const tm = document.createElement("i"); tm.textContent = hhmm(); b.firstChild.appendChild(tm);
    log.appendChild(b);
    while (log.children.length > 8) log.firstChild.remove();
    const span = b.lastChild;
    if (kind === "dpJ" && text.length > 0) {            // quick typing effect, at most ~0.6 s
      const step = Math.max(2, Math.ceil(text.length / 20)); let i = 0;
      const iv = setInterval(() => { i += step; span.textContent = text.slice(0, i); log.scrollTop = log.scrollHeight; if (i >= text.length) clearInterval(iv); }, 30);
    } else span.textContent = text;
    log.scrollTop = log.scrollHeight;
  }
  function readYou() {
    const t = (you && you.textContent || "").trim();
    if (!t || t === lastYou) return;
    lastYou = t;
    const m = t.match(/^([^:\n]{2,20}):\s*(.*)$/s)   /* NAMES_PATCH */;
    bubble("dpU", m ? m[1] : "YOU", m ? m[2] : t);
    logLine("You: " + (m ? m[2] : t));
  }
  function readMsg() {
    const t = (msg && msg.textContent || "").trim();
    if (!t || t === lastMsg) return;
    lastMsg = t;
    readYou();                                          // keep the order: question first, then answer
    bubble("dpJ", window.NAMES ? NAMES.title : "J.A.R.V.I.S.", t);
  }
  if (msg) { readMsg(); new MutationObserver(readMsg).observe(msg, {childList: true, characterData: true, subtree: true}); }
  if (you) new MutationObserver(readYou).observe(you, {childList: true, characterData: true, subtree: true});

  /* ---------- activity pill ---------- */
  const c = $("c"), act = document.createElement("div");
  act.id = "dpAct"; act.innerHTML = '<span class="dot"></span><span class="txt">LISTENING</span><span class="mode">OWNER</span>';
  if (c) c.appendChild(act);
  const SAY = {
    LISTENING: "LISTENING · SAY “HEY JARVIS”", PROCESSING: "THINKING…", WORKING: "WORKING ON IT…", TEACHING: "TEACHING",
    "HAND LESSON": "HAND LESSON", CONFIRM: "WAITING FOR YOUR YES / NO", BRIEFING: "BRIEFING", ALERT: "ALERT", ALARM: "ALARM RINGING",
    "RECONNECTING MIC": "RECONNECTING MICROPHONE", RETRYING: "RETRYING…", STOPPED: "OFFLINE", ERROR: "SYSTEM ERROR"
  };
  const stat = $("stat");
  let lastStat = "";
  function readStat() {
    const raw = (stat && stat.textContent || "").replace(/\.+$/, "").trim().toUpperCase();
    if (!raw || raw === lastStat) return;
    lastStat = raw;
    const key = Object.keys(SAY).find(k => raw.includes(k));
    act.querySelector(".txt").textContent = key ? SAY[key].replace("JARVIS", window.NAMES ? NAMES.bot.toUpperCase() : "JARVIS") : raw;
    act.classList.toggle("busy", /PROCESSING|WORKING|RETRYING|RECONNECTING|TEACHING|LESSON/.test(raw));
    act.classList.toggle("err", /ERROR|STOPPED|ALARM|ALERT|BRIDGE/.test(raw));
  }
  if (stat) { readStat(); new MutationObserver(readStat).observe(stat, {childList: true, characterData: true, subtree: true}); }

  /* ---------- mode changes (watch the theme classes that setTheme() sets) ---------- */
  const root = document.documentElement;
  const modeOf = () => root.classList.contains("study") ? "STUDY" : root.classList.contains("hand") ? "HAND" : root.classList.contains("guest") ? "GUEST" : "OWNER";
  let mode = modeOf();
  function readMode() {
    const m = modeOf();
    act.querySelector(".mode").textContent = m + " MODE";
    if (m === mode) return;
    const was = mode; mode = m;
    const text = m === "OWNER" ? was + " MODE OFF" : m + " MODE ENGAGED";
    showToast(text); logLine(text.charAt(0) + text.slice(1).toLowerCase());
  }
  readMode();
  new MutationObserver(readMode).observe(root, {attributes: true, attributeFilter: ["class"]});
})();
