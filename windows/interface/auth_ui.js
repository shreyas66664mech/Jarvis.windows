/* OWNER_AUTH_PATCH: small badge showing how JARVIS knows its owner (face / voice). Display only. */
(() => {
  const st = document.createElement("style");
  st.textContent = `#authBadge{position:fixed;left:14px;bottom:12px;z-index:60;font:600 11px/1 Orbitron,Rajdhani,Segoe UI,sans-serif;
    letter-spacing:.12em;padding:7px 11px;border-radius:14px;border:1px solid rgba(79,227,255,.5);background:rgba(3,16,24,.82);
    color:#4fe3ff;display:flex;gap:7px;align-items:center;pointer-events:none;transition:all .4s}
  #authBadge i{width:8px;height:8px;border-radius:50%;background:currentColor;box-shadow:0 0 8px currentColor}
  #authBadge.pending{color:#ffd24f;border-color:rgba(255,210,79,.5)} #authBadge.pending i{animation:abP 1s infinite}
  #authBadge.guest{color:#c9a0ff;border-color:rgba(201,160,255,.5)}
  @keyframes abP{50%{opacity:.25}}`;
  document.head.appendChild(st);
  const b = document.createElement("div"); b.id = "authBadge"; b.innerHTML = "<i></i><span>VERIFYING OWNER</span>";
  document.body.appendChild(b);
  const TXT = {face: "OWNER \u2713 FACE", voice: "OWNER \u2713 VOICE", pending: "VERIFYING OWNER", guest: "GUEST MODE"};
  let busy = false;
  setInterval(async () => {
    const a = window.pywebview && window.pywebview.api; if (!a || !a.get_state || busy) return;
    busy = true;
    try { const s = await a.get_state(); const k = TXT[s.auth] ? s.auth : "pending";
      b.className = k; b.lastChild.textContent = TXT[k]; } catch (e) {} finally { busy = false; }
  }, 1500);
})();
