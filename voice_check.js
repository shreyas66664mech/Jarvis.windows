/* J.A.R.V.I.S. VOICE CHECK — live panel that shows every step of hearing you:
   browser → microphone permission → voice files → sound level → speech → "Hey JARVIS" score
   → owner voice match → Gemini (speech to text) → what was heard.
   The first red line tells you what is wrong. Open: VOICE CHECK button, or say "voice check". */
(() => {
  const css = `
#vchk{position:fixed;left:10px;bottom:10px;z-index:350;width:min(380px,calc(100vw - 20px));display:none;border:1.5px solid var(--red);border-radius:9px;background:rgba(8,6,7,.96);padding:10px 12px;box-shadow:0 0 22px rgba(var(--acc),.35);font:600 13px var(--body)}
#vchk.open{display:block}
#vchk h3{margin:0 0 6px;font:700 13px var(--head);letter-spacing:.12em;color:var(--red);display:flex;justify-content:space-between;align-items:center}
#vchk .r{display:grid;grid-template-columns:118px 1fr;gap:6px;align-items:center;margin:3px 0}
#vchk .k{color:#aaa}
#vchk .v{color:#fff;overflow-wrap:anywhere}
#vchk .ok{color:#2dff7a}#vchk .bad{color:#ff5a5a}#vchk .warn{color:#ffd27a}
#vchk .bar{position:relative;height:9px;background:#222;border-radius:5px;overflow:hidden}
#vchk .bar b{position:absolute;left:0;top:0;bottom:0;background:#2dff7a;transition:width .1s}
#vchk .bar i{position:absolute;top:0;bottom:0;width:2px;background:#ffd27a}
#vchk .bar u{position:absolute;top:0;bottom:0;width:2px;background:#ff5a5a}
#vchkTip{margin-top:7px;padding:6px 8px;border-radius:6px;background:rgba(var(--acc),.15);color:#fff;font-size:14px}`;
  const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s);
  const row = (id, k) => `<div class="r"><span class="k">${k}</span><span class="v" id="${id}"></span></div>`;
  const bar = (id, k, mark) => `<div class="r"><span class="k">${k}</span><span class="bar"><b id="${id}"></b>${mark ? `<i style="left:${mark}%"></i>` : ""}<u id="${id}P" style="display:none"></u></span></div>`;
  document.body.insertAdjacentHTML("beforeend", `
<div id="vchk" role="dialog" aria-label="Voice check"><h3><span>VOICE CHECK</span><button class="btn" id="vchkX" type="button">CLOSE</button></h3>
  ${row("vcBr", "Browser")}${row("vcMic", "Microphone")}${row("vcEng", "Voice files")}${row("vcAud", "Audio")}
  ${bar("vcLvl", "Sound level", 0)}${bar("vcVad", "Speech heard", 50)}${bar("vcWake", "“Hey JARVIS”", 50)}
  ${row("vcCnt", "Counts")}${row("vcOwn", "Owner voice")}${row("vcKey", "Gemini")}${row("vcHeard", "Last heard")}
  <div id="vchkTip"></div>
</div>`);

  const el = id => document.getElementById(id);
  const set = (id, text, cls) => { const e = el(id); e.textContent = text; e.className = "v " + (cls || ""); };
  const C = {micPerm: "unknown", quietSince: 0, lastText: "", lastErr: "", lastAt: 0};
  try { navigator.permissions.query({name: "microphone"}).then(p => { C.micPerm = p.state; p.onchange = () => (C.micPerm = p.state); }); } catch {}

  /* remember what Gemini heard (or why it failed) */
  const _tr = transcribe;
  transcribe = async function (audio) {
    try { const t = await _tr.apply(this, arguments); C.lastText = t || "(nothing — only silence or noise)"; C.lastErr = ""; C.lastAt = Date.now(); return t; }
    catch (e) { C.lastErr = e && e.message || String(e); C.lastAt = Date.now(); throw e; }
  };

  function tick() {
    if (!el("vchk").classList.contains("open")) return;
    const st = (window.VoiceEngine && VoiceEngine.stats) || {};
    const tips = [];
    const chromeLike = /Chrome|Edg\//.test(navigator.userAgent) || !!window.JARVIS_APPLE;   // Safari is fine on Apple devices
    set("vcBr", (chromeLike ? (window.JARVIS_APPLE ? "Browser ✓" : "Chrome/Edge ✓") : "Not Chrome/Edge") + (window.isSecureContext ? "" : " · NOT secure (needs https)"), chromeLike && window.isSecureContext ? "ok" : "bad");
    if (!chromeLike) tips.push("Open JARVIS in Google Chrome or Microsoft Edge.");

    const perm = C.micPerm;
    set("vcMic", perm === "granted" ? "Allowed ✓" : perm === "denied" ? "BLOCKED" : "Not asked yet", perm === "granted" ? "ok" : perm === "denied" ? "bad" : "warn");
    if (perm === "denied") tips.push("The microphone is blocked. Click the 🔒 lock left of the address, set Microphone to Allow, then reload the page.");
    if (st.err) tips.push(st.err + ". Check that a microphone is plugged in and not used by another app.");

    const stage = V6.engineFailed ? "FAILED" : st.stage || "idle";
    const engTxt = stage === "downloading" || stage === "loading" ? `Downloading ${st.file || ""} · ${(st.mb || 0).toFixed(1)} of ~35 MB` :
      stage === "listening" ? "Ready ✓ (listening)" : stage === "idle" ? "Not started" : stage;
    set("vcEng", engTxt, stage === "listening" ? "ok" : stage === "FAILED" || stage === "mic error" ? "bad" : "warn");
    if (stage === "idle" && $("start").style.display !== "none") tips.push("Press ACTIVATE J.A.R.V.I.S. to start listening.");
    if (stage === "downloading" || stage === "loading") tips.push("Wait: the voice files are still downloading (only the first time). JARVIS can't hear you until this says Ready.");
    if (V6.engineFailed) tips.push("The voice engine could not start. Reload the page and press ACTIVATE again.");

    const aus = window.VoiceEngine ? VoiceEngine.audioState : "none";
    set("vcAud", aus === "running" ? "Running ✓" : aus === "suspended" ? "PAUSED by browser" : aus, aus === "running" ? "ok" : aus === "suspended" ? "bad" : "warn");
    if (aus === "suspended") { tips.push("The browser paused the audio. Click anywhere on the page once."); try { VoiceEngine.resume(); } catch {} }

    const lvl = Math.min(100, (st.level || 0) * 1000);
    el("vcLvl").style.width = lvl + "%";
    if (stage === "listening") {
      if (lvl < 0.4) { C.quietSince = C.quietSince || Date.now(); } else C.quietSince = 0;
      if (C.quietSince && Date.now() - C.quietSince > 4000)
        tips.push("No sound is reaching JARVIS. Check Windows Settings › System › Sound › Input: choose the right microphone and turn its volume up.");
    }
    el("vcVad").style.width = Math.round((st.vad || 0) * 100) + "%";
    el("vcWake").style.width = Math.round((st.wake || 0) * 100) + "%";
    const pk = el("vcWakeP"); pk.style.display = st.wakePeak > 0.02 ? "" : "none"; pk.style.left = Math.min(99, Math.round((st.wakePeak || 0) * 100)) + "%";
    set("vcCnt", `wake words ${st.wakes || 0} · interrupts ${st.barges || 0} · sentences ${st.utter || 0}`);

    if (!V6.owner) set("vcOwn", "Not learned (everyone is obeyed)", "warn");
    else if (V6.guest) set("vcOwn", "Guest mode on (everyone is obeyed)", "ok");
    else if (V6.lastScore == null) set("vcOwn", "Learned ✓ · say a command to test", "ok");
    else {
      const good = V6.lastScore >= OWNER_MIN;
      set("vcOwn", `Last match ${(V6.lastScore * 100).toFixed(0)}% (needs ${OWNER_MIN * 100}%) ${good ? "✓ you" : "✗ NOT matched"}`, good ? "ok" : "bad");
      if (!good && Date.now() - V6.lastScoreAt < 60000)
        tips.push("JARVIS heard you but didn't recognise your voice (different mic?). Say “Hey JARVIS, learn my voice” or press SETUP and record your voice again on this computer.");
    }

    set("vcKey", gkey ? (C.lastErr ? "Error: " + C.lastErr : "Key saved ✓") : "NO KEY", gkey && !C.lastErr ? "ok" : "bad");
    if (!gkey) tips.push("Add your Gemini API key (SETTINGS or SETUP). Without it JARVIS can't turn your voice into words.");
    else if (C.lastErr && Date.now() - C.lastAt < 60000) tips.push("Gemini could not read your speech: " + C.lastErr);
    set("vcHeard", C.lastText ? "“" + C.lastText + "”" : "—");

    if (!tips.length && stage === "listening") {
      if ((st.wakes || 0) === 0) tips.push(st.wakePeak > 0.2 ? "Almost! Say “Hey JARVIS” a little louder and clearer, close to the mic." :
        "Everything is ready. Say “Hey JARVIS” clearly — the yellow line on the “Hey JARVIS” bar is where it wakes.");
      else tips.push("All good ✓ JARVIS is hearing you.");
    }
    el("vchkTip").textContent = tips[0] || "Checking…";
    el("vchkTip").style.color = /All good|Everything is ready/.test(tips[0] || "") ? "#2dff7a" : "#fff";
    setTimeout(tick, 200);
  }
  function openCheck() { el("vchk").classList.add("open"); tick(); }
  el("vchkX").addEventListener("click", () => el("vchk").classList.remove("open"));

  /* buttons: start screen + dashboard */
  el("setB2").insertAdjacentHTML("afterend", ` <button class="btn" id="vcOpen1" type="button">VOICE CHECK</button>`);
  el("vcOpen1").addEventListener("click", openCheck);
  const sb = el("setB");
  if (sb) { sb.insertAdjacentHTML("afterend", ` <button class="btn" id="vcOpen2" type="button">VOICE CHECK</button>`); el("vcOpen2").addEventListener("click", openCheck); }

  /* "voice check" / "mic check" by voice or typing (it only shows information) */
  const VC = /^(?:(?:hey |ok )?jarvis[ ,]*)?(voice|mic|microphone)\s+(check|test|doctor|status)[.!?]?$/i;
  const _h = handle;
  handle = async function (text) {
    if (VC.test(String(text || "").trim())) { openCheck(); say("Here is the voice check. The first line in the box tells you if anything is wrong."); return; }
    return _h.apply(this, arguments);
  };
  window.openVoiceCheck = openCheck;
})();
