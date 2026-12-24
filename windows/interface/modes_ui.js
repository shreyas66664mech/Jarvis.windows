/* MODES panel: replaces the decorative "Neural Status" panel.
   Shows every mode, whether it is ON, its colour, and what to say. Display only. */
(() => {
  const w1 = document.getElementById("w1");
  const pnl = w1 && w1.closest(".pnl");
  if (!pnl) return;
  const css = `
#modes{display:flex;flex-direction:column;gap:.45vh;height:100%;overflow:auto}
#modes .m{display:flex;align-items:center;gap:.7vw;padding:.35vh .6vw;border:1px solid rgba(255,255,255,.1);border-left:4px solid var(--mc);
  background:rgba(255,255,255,.02);cursor:default;transition:background .25s,box-shadow .25s}
#modes .m.on{background:color-mix(in srgb,var(--mc) 16%,transparent);box-shadow:0 0 14px color-mix(in srgb,var(--mc) 45%,transparent) inset}
#modes .ic{font-size:clamp(15px,1.25vw,22px);width:1.6em;text-align:center}
#modes .tx{flex:1;min-width:0}
#modes .nm{font:700 clamp(9px,.72vw,13px) var(--head,"Orbitron");letter-spacing:.1em;color:#fff}
#modes .hint{font:600 clamp(8px,.62vw,11px) var(--body,"Rajdhani");color:var(--dim,#8aa);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#modes .st{font:700 clamp(8px,.62vw,11px) var(--head,"Orbitron");letter-spacing:.08em;padding:2px 6px;border:1px solid rgba(255,255,255,.25);color:#999}
#modes .m.on .st{color:#000;background:var(--mc);border-color:var(--mc)}`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  const MODES = [
    {k: "owner", ic: "🛡️", nm: "OWNER MODE", c: "#ff2d3d", hint: "Default · only your voice", say: "guest mode off"},
    {k: "guest", ic: "👥", nm: "GUEST MODE", c: "#2f7bff", hint: 'Say "guest mode on / off"', on: "guest mode on", off: "guest mode off"},
    {k: "study", ic: "📚", nm: "STUDY MODE", c: "#22e07a", hint: 'Say "study mode on / off"', on: "study mode on", off: "study mode off"},
    {k: "hand", ic: "✋", nm: "HAND MODE", c: "#b44dff", hint: 'Say "hand mode on / off"', on: "hand mode on", off: "hand mode off"},
    {k: "auto", ic: "⚙️", nm: "AUTOMATION", c: "#ff8a1f", hint: 'Say "allow / block automation"'},  /* AUTOMATION_PATCH */
    {k: "d3", ic: "🧊", nm: "3D VIEW", c: "#4fe3ff", hint: 'Say "3D mode on / off"' /* VOICE_ONLY_MODES_PATCH */},
    {k: "help", ic: "❓", nm: "ALL COMMANDS", c: "#ffd84d", hint: 'Say "what can you do"'},
  ];
  pnl.querySelector(".ph").firstChild.textContent = "MODES ";
  pnl.style.flex = "2.1";                       // more room for the modes list
  const body = pnl.querySelector(".pb");
  [...body.children].forEach(ch => ch.style.display = "none");   // keep the old canvases (scripts still draw them)
  const box = document.createElement("div"); box.id = "modes";
  box.innerHTML = MODES.map(m => `<div class="m" data-k="${m.k}" style="--mc:${m.c}"><span class="ic">${m.ic}</span>
    <span class="tx"><div class="nm">${m.nm}</div><div class="hint">${m.hint}</div></span><span class="st">OFF</span></div>`).join("");
  body.appendChild(box);

  const state = {};
  const api = () => window.pywebview && window.pywebview.api;
  /* READ-ONLY: modes change only by the owner's voice commands, never by clicking. */
  window.ModesUI = { update(s) {
    Object.assign(state, {guest: !!s.guest, study: !!s.study, hand: !!s.hand, help: !!s.help_open,
      d3: document.documentElement.classList.contains("d3")});
    state.owner = !state.guest;
    state.auto = s.automation === "allowed";
    box.querySelectorAll(".m").forEach(r => { const on = !!state[r.dataset.k]; r.classList.toggle("on", on);
      r.querySelector(".st").textContent = on ? "ON" : "OFF"; });
  } };
})();
