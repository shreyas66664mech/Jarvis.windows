/* J.A.R.V.I.S. FIRST-TIME SETUP (Windows browser version)
   Shows once, the first time JARVIS is opened on a computer:
     1. your name + Gemini API key (checked with Google)
     2. owner voice — JARVIS learns your voice so only you are obeyed
     3. voice command test — "Hey JARVIS, what time is it?"
     4. hand gesture test — open palm, then fist
   Everything stays saved in this browser only. "SETUP" on the start screen opens it again. */
(() => {
  const css = `
#wiz{position:fixed;inset:0;z-index:400;display:none;place-items:center;background:rgba(0,0,0,.88);padding:14px}
#wiz.open{display:grid}
#wbox{width:min(560px,100%);max-height:94vh;overflow:auto;border:1.5px solid var(--red);border-radius:10px;background:#0a0708;padding:18px 20px;box-shadow:0 0 30px rgba(var(--acc),.35)}
#wbox h2{margin:0 0 4px;font:700 18px var(--head);letter-spacing:.16em;color:var(--red)}
#wbox .wsub{color:#aaa;font-size:13px;margin-bottom:12px}
.wstep{border:1px solid #333;border-radius:8px;padding:10px 12px;margin:8px 0;opacity:.55}
.wstep.cur{opacity:1;border-color:var(--red)}
.wstep.ok{opacity:1;border-color:#2dff7a}
.wstep h3{margin:0 0 6px;font:700 13px var(--head);letter-spacing:.1em;display:flex;justify-content:space-between}
.wstep h3 i{font-style:normal;color:#2dff7a}
.wstep .wb{display:none}
.wstep.cur .wb{display:block}
.wstep input{width:100%;box-sizing:border-box;margin:3px 0 7px}
.wmsg{min-height:18px;font-size:14px;color:#ffd27a;margin:6px 0}
.wrow{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}
#wline{display:none;margin:8px 0;padding:12px 14px;border:2px solid #2dff7a;border-radius:8px;background:rgba(45,255,122,.1);color:#fff;font:700 22px/1.35 var(--body);text-align:center}
#wline.on{display:block}
#wline small{display:block;font:700 12px var(--head);letter-spacing:.12em;color:#2dff7a;margin-bottom:6px}
#wsay{font:700 16px var(--body);color:#fff;background:rgba(var(--acc),.15);border-radius:6px;padding:6px 9px;margin:6px 0}`;
  const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s);
  document.body.insertAdjacentHTML("beforeend", `
<div id="wiz" role="dialog" aria-modal="true" aria-labelledby="wh"><div id="wbox">
  <h2 id="wh">J.A.R.V.I.S. SETUP</h2>
  <div class="wsub">Four quick steps. Do this once on each device.</div>

  <div class="wstep" id="ws1"><h3>1 · NAME &amp; GEMINI KEY <i></i></h3><div class="wb">
    <label class="lbl" for="wname">YOUR NAME</label><input id="wname" placeholder="e.g. Shreyas" autocomplete="off">
    <label class="lbl" for="wkey">GEMINI API KEY</label><input id="wkey" type="password" placeholder="Paste your Gemini API key" autocomplete="off">
    <p class="note">Saved only in this browser. Get a free key at aistudio.google.com/apikey.</p>
    <div class="wmsg" id="wm1"></div>
    <div class="wrow"><button class="btn main" id="wk" type="button">SAVE &amp; CHECK KEY</button></div>
  </div></div>

  <div class="wstep" id="ws2"><h3>2 · OWNER VOICE <i></i></h3><div class="wb">
    <p class="note">JARVIS starts the microphone and learns your voice. After each beep, read the sentence shown in the green box. Then JARVIS obeys only you.</p>
    <div id="wline"><small id="wlineS">GET READY</small><span id="wlineT"></span></div>
    <div class="wmsg" id="wm2"></div>
    <div class="wrow"><button class="btn main" id="wv" type="button">START MIC &amp; LEARN MY VOICE</button><button class="btn" id="wv2" type="button">KEEP MY SAVED VOICE</button></div>
  </div></div>

  <div class="wstep" id="ws3"><h3>3 · VOICE COMMAND TEST <i></i></h3><div class="wb">
    <p class="note">Say this out loud:</p><div id="wsay">“Hey JARVIS, what time is it?”</div>
    <div class="wmsg" id="wm3">Listening for your command…</div>
    <div class="wrow"><button class="btn" id="wc" type="button">SKIP</button></div>
  </div></div>

  <div class="wstep" id="ws4"><h3>4 · HAND GESTURE TEST <i></i></h3><div class="wb">
    <p class="note">Allow the camera. Show an ✋ open palm, then a ✊ fist, to the camera.</p>
    <div class="wmsg" id="wm4"></div>
    <div class="wrow"><button class="btn main" id="wg" type="button">START CAMERA TEST</button><button class="btn" id="wg2" type="button">SKIP</button></div>
  </div></div>

  <div class="wmsg" id="wdone"></div>
  <div class="wrow"><button class="btn main" id="wfin" type="button" style="display:none">FINISH</button><button class="btn" id="wlater" type="button">CLOSE</button></div>
</div></div>`);

  const W = {step: 0, cmdWait: false};
  const el = id => document.getElementById(id);
  function show(n) {
    W.step = n;
    for (let i = 1; i <= 4; i++) el("ws" + i).classList.toggle("cur", i === n);
    el("wfin").style.display = n > 4 ? "" : "none";
    if (n > 4) el("wdone").textContent = "All set. Say “Hey JARVIS” any time.";
    if (n === 3) W.cmdWait = true;
  }
  function pass(n, note) {
    el("ws" + n).classList.add("ok"); el("ws" + n).querySelector("h3 i").textContent = "✓ " + (note || "DONE");
    show(n + 1);
  }
  function open() {
    el("wname").value = uname || ""; el("wkey").value = gkey || "";
    el("wv2").style.display = V6.owner ? "" : "none";
    el("wiz").classList.add("open"); show(1);
  }
  function close() { el("wiz").classList.remove("open"); W.cmdWait = false; }

  /* 1 — name + key */
  el("wk").addEventListener("click", async () => {
    const k = el("wkey").value.trim();
    if (!k) { el("wm1").textContent = "Paste your Gemini API key first."; return; }
    el("sname").value = el("wname").value.trim(); el("skey").value = k;
    el("sf").requestSubmit();                                // reuse the normal SETTINGS save
    el("wm1").textContent = "Checking the key with Google…";
    try {
      const r = await fetch("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1", {headers: {"x-goog-api-key": k}});
      if (!r.ok) throw new Error(r.status);
      el("wm1").textContent = ""; pass(1, "KEY WORKS");
    } catch (e) {
      el("wm1").textContent = "Google did not accept this key (" + (e.message || e) + "). Check it and try again.";
    }
  });

  /* 2 — owner voice */
  function startMic() {
    if (el("start").style.display !== "none") {
      store.set("jarvis.lastBrief", new Date().toDateString());   // no long briefing during setup
      el("go").click();
    }
  }
  el("wv").addEventListener("click", async () => {
    el("wv").disabled = true; startMic();
    el("wm2").textContent = "Starting the voice engine… (the first time it downloads voice files, this can take a few minutes)";
    const t0 = Date.now();
    while (!V6.engine && !V6.engineFailed && Date.now() - t0 < 600000) await wait(500);
    if (!V6.engine) { el("wm2").textContent = "The voice engine could not start. Allow the microphone and use Chrome or Edge, then try again."; el("wv").disabled = false; return; }
    await VoiceEngine.speakerReady();
    el("wm2").textContent = "After each beep, read the green sentence out loud.";
    el("wline").classList.add("on"); el("wlineT").textContent = "Listen to JARVIS…";
    const _say2 = say, _st2 = status;          // show JARVIS's sentences big, right here in the box
    say = function (t) { const m = String(t).match(/Say:\s*[“"](.+?)[”"]/); el("wlineT").textContent = m ? m[1] : t; return _say2.apply(this, arguments); };
    status = function (t) { if (/RECORDING/.test(t)) el("wlineS").textContent = "🎤 SPEAK NOW · " + t.replace(/RECORDING YOUR VOICE\s*/, ""); return _st2.apply(this, arguments); };
    const before = V6.owner;
    await learnVoice();
    say = _say2; status = _st2; el("wline").classList.remove("on"); el("wlineS").textContent = "GET READY"; el("wv").disabled = false;
    if (V6.owner && V6.owner !== before) { el("wm2").textContent = ""; pass(2, "VOICE SAVED"); }
    else el("wm2").textContent = "Your voice was not saved. Press the button and try again in a quiet place.";
  });
  el("wv2").addEventListener("click", () => { startMic(); pass(2, "SAVED VOICE KEPT"); });

  /* 3 — voice command: the next command JARVIS hears passes this step */
  const _h = handle;
  handle = async function (text, tapAt) {
    if (W.cmdWait && W.step === 3 && el("wiz").classList.contains("open")) {
      W.cmdWait = false; el("wm3").textContent = "Heard: “" + text + "”"; setTimeout(() => pass(3, "HEARD YOU"), 1200);
    }
    return _h.apply(this, arguments);
  };
  el("wc").addEventListener("click", () => { W.cmdWait = false; pass(3, "SKIPPED"); });

  /* 4 — gestures */
  el("wg").addEventListener("click", async () => {
    el("wg").disabled = true; el("wm4").textContent = "Starting the camera and hand tracker…";
    const wasOn = V6.hand;
    try { await handOn(); } catch (e) { el("wm4").textContent = e.message || "The camera could not start."; el("wg").disabled = false; return; }
    const seen = {open: false, fist: false}; const t0 = Date.now();
    while (Date.now() - t0 < 60000 && !(seen.open && seen.fist)) {
      if (HAND.pose in seen) seen[HAND.pose] = true;
      el("wm4").textContent = (seen.open ? "✋ open palm ✓  " : "Show ✋ open palm…  ") + (seen.open ? (seen.fist ? "✊ fist ✓" : "Now show ✊ fist…") : "");
      await wait(150);
    }
    if (!wasOn) handOff();
    el("wg").disabled = false;
    if (seen.open && seen.fist) pass(4, "HANDS SEEN");
    else el("wm4").textContent = "I couldn't see both gestures. Use good light and keep your hand in front of the camera, then try again.";
  });
  el("wg2").addEventListener("click", () => pass(4, "SKIPPED"));

  el("wfin").addEventListener("click", () => { store.set("jarvis.setupDone", true); close(); });
  el("wlater").addEventListener("click", close);

  /* a SETUP button on the start screen, and open by itself the first time */
  el("setB2").insertAdjacentHTML("afterend", ` <button class="btn" id="wopen" type="button">SETUP</button>`);
  el("wopen").addEventListener("click", open);
  if (!store.get("jarvis.setupDone", false) && !AJ) setTimeout(() => { if (!(window.JARVIS_APPLE && JARVIS_APPLE.browserOnly)) open(); }, 300);   // iPhone: first the Home Screen, then the setup
})();
