/* J.A.R.V.I.S. PHONE v6 — same as the Windows JARVIS:
   - "Hey JARVIS" wake word and voice engine running on the phone (voice_engine.js)
   - OWNER VOICE LOCK: only the owner's voice is obeyed ("Hey JARVIS, learn my voice" once)
   - GUEST MODE: "guest mode on" lets everyone talk to JARVIS (theme turns blue)
   - GESTURE MODE: "gesture mode on" — the front camera reads your hand (theme turns purple)
   Modes change only by the owner's voice: typed mode commands are refused. */

/* ---------------- styles ---------------- */
(() => {
  const css = `
html.guest:not(.study):not(.hand){--red:#2f7bff;--acc:47,123,255;--dk1:20,55,130;--dk2:8,22,55;--dk3:25,75,170;--dk4:4,10,28}
html.hand:not(.study){--red:#b44dff;--acc:180,77,255;--dk1:85,30,125;--dk2:36,12,52;--dk3:105,40,155;--dk4:15,6,24}
html.guest:not(.study):not(.hand) #pet{filter:hue-rotate(218deg) saturate(1.2)}
html.hand:not(.study) #pet{filter:hue-rotate(272deg) saturate(1.1)}
#handBox{position:fixed;right:10px;top:54px;width:150px;z-index:300;display:none;border:1.5px solid #b44dff;border-radius:8px;overflow:hidden;background:#0b0614;box-shadow:0 0 18px rgba(180,77,255,.45)}
#handBox.on{display:block}
#handBox .h{display:flex;justify-content:space-between;padding:3px 7px;font:700 10px var(--head);letter-spacing:.08em;color:#e7c9ff;background:rgba(180,77,255,.25)}
#handBox .h i{font-style:normal;color:#d18bff;animation:hblink 1.2s infinite}
@keyframes hblink{50%{opacity:.3}}
#handBox video{display:block;width:100%;height:112px;object-fit:cover;transform:scaleX(-1)}
#handBox .g{padding:4px 7px;color:#fff;font:600 11px var(--body);min-height:15px}
#handBox.lesson{width:250px}
#gLesson{display:none;padding:6px 8px;background:rgba(180,77,255,.18);border-top:1px solid #b44dff;color:#fff;font:700 15px/1.25 var(--body);text-align:center}
#gLesson b{display:block;font-size:28px;line-height:1.1}
#gLesson small{display:block;color:#e7c9ff;font:600 11px var(--body);margin-top:3px}
#gLesson.pass{background:rgba(34,224,122,.25)}
#gLesson .sign{display:block;font-size:44px;line-height:1.15;filter:drop-shadow(0 0 10px #b44dff) drop-shadow(0 0 4px #d18bff);animation:gwave 1.6s ease-in-out infinite;transform-origin:50% 80%}
#gLesson .how{display:block;text-align:left;font:600 11px/1.3 var(--body);color:#fff;margin-top:4px}
#gLesson .how i{font-style:normal;color:#d18bff;font-weight:800}
#gLesson .ex{display:block;text-align:left;margin-top:5px;padding:4px 6px;border-radius:4px;background:rgba(255,216,77,.14);border:1px solid #ffd84d;color:#ffe98a;font:600 11px/1.3 var(--body)}
@keyframes gwave{0%,100%{transform:rotate(-10deg)}50%{transform:rotate(10deg) scale(1.06)}}
#handBox.lesson #gLesson{display:block}
.gguide{margin:3px 0 4px;padding:3px 6px;border:1px solid rgba(180,77,255,.35);border-left:3px solid #b44dff;opacity:.75}
.gguide.on{opacity:1;background:rgba(180,77,255,.12);box-shadow:0 0 10px rgba(180,77,255,.35) inset}
.gguide .gt{font:700 10px var(--head);letter-spacing:.08em;color:#e7c9ff;margin-bottom:2px}
.gguide .gr{display:flex;gap:6px;font:600 11px var(--body);color:#cbb;padding:1px 2px}
.gguide .gr span:first-child{width:18px;text-align:center}
.gguide .gr em{font-style:normal;flex:1}
.gguide .gr.cur{background:#b44dff;color:#fff;border-radius:3px}
.gguide .gr.ok em::after{content:" ✅"}
#v6dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:4px;background:#2dff7a;transition:transform .08s}`;
  const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s);
  document.body.insertAdjacentHTML("beforeend",
    `<div id="handBox" aria-live="polite"><div class="h"><span>GESTURE MODE</span><i>● LIVE</i></div><video id="handVid" playsinline muted></video><div class="g" id="handG">Show your hand</div><div id="gLesson"></div></div>`);
})();

const V6 = {
  engine: false, engineFailed: false, enrolling: false, lastReject: 0, lastSay: "",
  owner: (() => { const o = store.get("jarvis.owner", null); return Array.isArray(o) && o.length === 512 ? Float32Array.from(o) : null; })(),
  guest: store.get("jarvis.guest", false), hand: false
};
const OWNER_MIN = 0.45;   // the same limit as Windows
const NOT_OWNER_MSG = "Sorry, I don't recognise your voice. I only take commands from my owner. Please call my owner, or ask for guest mode.";

/* ---------------- colours: study green > gesture purple > guest blue > owner red ---------------- */
function applyTheme() {
  const h = document.documentElement;
  h.classList.toggle("guest", V6.guest); h.classList.toggle("hand", V6.hand);
  ACC = study ? "45,255,122" : V6.hand ? "180,77,255" : V6.guest ? "47,123,255" : "255,45,61";
}
const _setStudy = setStudy;
setStudy = function (on) { _setStudy(on); applyTheme(); };

const _say = say;
say = function (t) { V6.lastSay = t; _say(t); };

/* ---------------- speech to text: Gemini listens to the recorded command ---------------- */
async function transcribe(audio) {
  if (!gkey) throw {message: "Add your Gemini API key in SETTINGS first."};
  const prompt = "Transcribe this short voice command exactly as spoken. The speaker is talking to an assistant named JARVIS, in English (Indian accent) or Kannada" +
    (kannada ? " (they are probably speaking Kannada)" : "") + ". Write Kannada in Kannada script. Reply with only the spoken words, nothing else. If there is no clear speech meant for the assistant (silence, noise, breathing, music, TV, or other people talking in the background), reply with exactly: NONE";   // SILENCE_PATCH
  const body = {contents: [{role: "user", parts: [{inline_data: {mime_type: "audio/wav", data: VoiceEngine.toWavB64(audio)}}, {text: prompt}]}],
    generationConfig: {temperature: 0, thinkingConfig: {thinkingLevel: "minimal"}}};
  let err = "I couldn't hear that clearly.";
  for (const m of GMODELS) {
    const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), 12000);   // FINAL_PATCH: was 15 s
    try {
      let r = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent",
        {method: "POST", headers: {"Content-Type": "application/json", "x-goog-api-key": gkey}, body: JSON.stringify(body), signal: ctl.signal});
      if (r.status === 400) {                     // model without thinking settings: ask again without them
        const b2 = JSON.parse(JSON.stringify(body)); delete b2.generationConfig.thinkingConfig;
        r = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent",
          {method: "POST", headers: {"Content-Type": "application/json", "x-goog-api-key": gkey}, body: JSON.stringify(b2), signal: ctl.signal});
      }
      const j = await r.json(); clearTimeout(timer);
      if (r.ok) {
        const t = ((j.candidates && j.candidates[0] && j.candidates[0].content && j.candidates[0].content.parts) || []).map(p => p.text || "").join("");
        const out = t.replace(/^["'“”\s]+|["'“”\s]+$/g, "").trim();
        return /^[(\[]?\s*none\s*[)\]]?[.!]?$/i.test(out) ? "" : out;
      }
      err = (j.error && j.error.message) || "Gemini error " + r.status;
      if (r.status === 401 || r.status === 403) break;
      if (r.status === 429) { err = "Gemini limit reached for now. Try again in a minute."; break; }
    } catch (e) { clearTimeout(timer); err = ctl.signal.aborted ? "Gemini took too long to hear that." : "No internet connection."; if (!ctl.signal.aborted) break; }
  }
  throw {message: err};
}

/* ---------------- owner voice ---------------- */
async function isOwner(audio) {
  if (!V6.owner || V6.guest) return true;
  try {
    const s = VoiceEngine.cosine(await VoiceEngine.embed(audio), V6.owner);
    console.log("JARVIS voice check score", s.toFixed(2));
    V6.lastScore = s; V6.lastScoreAt = Date.now();   // VOICE_CHECK_PATCH
    return s >= OWNER_MIN;
  } catch (e) { console.warn("voice check:", e.message || e); return false; }
}
function notOwner() {
  if (Date.now() - V6.lastReject < 15000) return;
  V6.lastReject = Date.now(); say(NOT_OWNER_MSG); speak(NOT_OWNER_MSG, "en-IN");
}
async function learnVoice() {
  if (!V6.engine) { const m = "My on-phone voice engine is not running, so I can't learn your voice on this phone."; say(m); speak(m, "en-IN"); return; }
  V6.enrolling = true; drawModes();
  const lines = ["Hey JARVIS, what is the weather like today?", "Remind me to call my mother at six in the evening.", "Now say anything you like for a few seconds."];
  await speak("I will learn your voice. After each beep, read the sentence on the screen.", "en-IN");
  const embs = [];
  for (let i = 0, tries = 0; i < lines.length && tries < 6; tries++) {
    say(`(${i + 1}/3) Say: “${lines[i]}”`); status(`RECORDING YOUR VOICE ${i + 1}/3`);
    await wait(250); beep(1000, 120); await wait(250);
    const a = await VoiceEngine.recordOnce(9000);
    let e = null;
    if (a.length >= 16000) try { e = await VoiceEngine.embed(a); } catch (x) { console.warn(x); }
    if (!e) { say("I didn't hear you. Let's try that one again."); await speak("I didn't hear you. Again, please.", "en-IN"); continue; }
    embs.push(e); i++;
  }
  V6.enrolling = false;
  if (embs.length < 2) { const m = "Sorry, I couldn't learn your voice. Say: Hey JARVIS, learn my voice, to try again."; say(m); status("LISTENING..."); drawModes(); speak(m, "en-IN"); return; }
  const v = new Float32Array(512); for (const e of embs) for (let k = 0; k < 512; k++) v[k] += e[k];
  let n = 0; for (const a of v) n += a * a; n = Math.sqrt(n) || 1; for (let k = 0; k < 512; k++) v[k] /= n;
  V6.owner = v; store.set("jarvis.owner", Array.from(v));
  V6.guest = false; store.set("jarvis.guest", false); applyTheme();
  remember("event", "Owner voice learned");
  const m = `Done, ${NAME()}. I know your voice now and I will only obey you. Say “guest mode on” to let others use me.`;
  say(m); status("LISTENING..."); drawModes(); speak(m, "en-IN");
}

/* ---------------- what JARVIS does with each recording ---------------- */
async function onUtterance(audio, info) {
  if (V6.enrolling) return;
  if (!alarm.on && !(await isOwner(audio))) {           // "stop" for a ringing alarm works for anyone
    if (info.wake && !speakingNow) notOwner();
    status("LISTENING..."); return;
  }
  if (info.wakeOnly) {
    sleep(false); say("Yes, " + NAME() + "?"); status("LISTENING..."); followUntil = Date.now() + 10000;
    speak("Yes?", "en-IN"); return;
  }
  status("HEARING..."); $("heard").textContent = "…";
  let text = "";
  try { text = await transcribe(audio); } catch (e) { say(e.message || "I couldn't hear that."); status("LISTENING..."); return; }
  status(listening ? "LISTENING..." : "READY");
  if (!text) { if (info.wake) { say("Yes, " + NAME() + "?"); followUntil = Date.now() + 10000; } return; }
  const m = text.match(WAKE);
  if (!info.wake && !(m && m.index < 4) && !(pendingSend && Date.now() < pendingSend.until) &&
      (info.speechMs < 400 || JUNK.test(text.trim()))) { console.log("ignored noise:", text); status(listening ? "LISTENING..." : "READY"); return; }
  $("heard").textContent = text;
  if (info.wake || (m && m.index < 4)) {
    const rest = (m ? m[1] : text).replace(/^[\s,.!?]+/, "").trim();
    sleep(false);
    if (!rest.replace(/[.,!?]/g, "").trim()) { say("Yes, " + NAME() + "?"); followUntil = Date.now() + 10000; speak("Yes?", "en-IN"); return; }
    return handle(rest);
  }
  handle(text);
}
const JUNK = /^(h+m+|m+|uh+|um+|ah+|oh+|eh+|thank you|thanks|you|bye|hello|hi|hey|ಹಾಂ|ಹೂಂ|ಹಾ|ಏನು|ಏನ್|ಧನ್ಯವಾದ(ಗಳು)?|ನಮಸ್ಕಾರ)[\s.!?।,]*$/i;   // filler without "Hey JARVIS"
const ENGINE_CB = {
  onUtterance,
  onWake() {
    if (navigator.vibrate) try { navigator.vibrate(30); } catch {}
    if (speakingNow) { if (lessonRun.on) stopLesson(); else stopSpeaking(); }
    sleep(false); status("LISTENING..."); $("heard").textContent = "…";
  },
  onBarge() {                                           // BARGE_IN: you spoke while I was talking
    if (lessonRun.on) stopLesson(); else stopSpeaking();
    sleep(false); status("LISTENING..."); $("heard").textContent = "…"; followUntil = Date.now() + 10000;
  },
  onLevel(p) { const d = $("v6dot"); if (d) d.style.transform = "scale(" + (1 + Math.min(p, 1) * 0.9).toFixed(2) + ")"; },
  follow: () => !V6.enrolling && !speakingNow && !busy && (Date.now() < followUntil || alarm.on || !!(pendingSend && Date.now() < pendingSend.until)),
  speaking: () => speakingNow,
  async bargeOwner(audio) {                             // BARGE_OWNER_PATCH: is it really the owner talking?
    if (!V6.owner || V6.guest) return null;
    const s = VoiceEngine.cosine(await VoiceEngine.embed(audio), V6.owner);
    return s >= 0.30;                                   // computer voices score about 0.1, the owner 0.45+
  }
};

/* ---------------- use the engine instead of the old listeners ---------------- */
const _startEar = startEar, _stopEar = stopEar, _recStart = recStart, _earPause = earPause, _setLang = setLang;
startEar = function () {
  if (V6.engine) { listening = true; VoiceEngine.resume(); keepAwake(); drawModes(); return true; }
  if (window.VoiceEngine && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.WebAssembly && !V6.engineFailed) {
    listening = true; keepAwake(); drawModes(); status("STARTING VOICE ENGINE...");
    VoiceEngine.start(ENGINE_CB).then(() => {
      V6.engine = true;
      try { rec && rec.abort(); } catch {} try { AJ && AJ.listen(false, "en-IN"); } catch {}
      if (!listening) { VoiceEngine.stop(); V6.engine = false; }
      status(listening ? "LISTENING..." : "READY"); drawModes();
      VoiceEngine.speakerReady().then(drawModes);
    }).catch(e => {
      console.error("voice engine:", e); V6.engineFailed = true;
      say("My on-phone voice engine could not start (" + (e.message || e) + "), so I'm using the basic listener. The owner voice lock needs the engine.");
      _startEar(); drawModes();
    });
    return true;
  }
  return _startEar();
};
stopEar = function () { if (V6.engine) { VoiceEngine.stop(); V6.engine = false; } _stopEar(); };
recStart = function () { if (V6.engine) return; _recStart(); };
earPause = function (p) { if (V6.engine) { recPaused = p; return; } _earPause(p); };   // the engine keeps listening for "Hey JARVIS" while I talk
setLang = function (kn) { if (V6.engine) { const r = recPaused; recPaused = true; _setLang(kn); recPaused = r; } else _setLang(kn); };
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && V6.engine) VoiceEngine.resume(); });
document.addEventListener("click", () => { if (V6.engine) VoiceEngine.resume(); }, true);

/* ---------------- GESTURE MODE (front camera + MediaPipe hands) ---------------- */
const HV = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14";
const HAND = {lm: null, stream: null, timer: 0, pose: "none", since: 0, done: false};
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
function classify(lm) {                               // the same rules as the Windows hand mode
  const w = lm[0], scale = Math.max(1e-6, dist(w, lm[9]));
  const ext = [[8, 6], [12, 10], [16, 14], [20, 18]].map(([t, p]) => dist(w, lm[t]) > dist(w, lm[p]) * 1.15);
  const thumb = dist(lm[4], lm[5]) > 0.55 * scale && dist(lm[4], lm[17]) > dist(lm[2], lm[17]) * 1.1;
  const ys = lm.slice(5).map(p => p.y);
  if (ext.every(Boolean) && thumb) return "open";
  if (!ext.some(Boolean)) {
    if (thumb && lm[4].y < Math.min(...ys) - 0.15 * scale) return "thumbs_up";
    if (thumb && lm[4].y > Math.max(...ys) + 0.15 * scale) return "thumbs_down";
    return "fist";
  }
  if (ext[0] && ext[1] && !ext[2] && !ext[3]) return "peace";
  if (ext[0] && !ext[2] && !ext[3]) return "point";
  return "none";
}
const G_NAME = {open: "✋ OPEN PALM — listening", fist: "✊ FIST — stop", thumbs_up: "👍 YES", thumbs_down: "👎 NO", peace: "✌️ PEACE — repeat", point: "☝️ POINT", none: "Show your hand"};
const G_HOLD = {open: 700, fist: 700, peace: 1000, thumbs_up: 450, thumbs_down: 450};
function gesture(pose) {
  if (pose === "open") {
    sleep(false); say("Yes, " + NAME() + "? I'm listening."); status("LISTENING..."); followUntil = Date.now() + 10000;
    if (speakingNow) stopSpeaking(); speak("Yes?", "en-IN");
  } else if (pose === "fist") {
    if (alarm.on) stopAlarm(); else if (lessonRun.on) stopLesson(); else stopSpeaking();
    say("Okay."); followUntil = Date.now() + 8000;
  } else if (pose === "thumbs_up" || pose === "thumbs_down") {
    const yes = pose === "thumbs_up";
    if (pendingSend && Date.now() < pendingSend.until) handle(yes ? "yes" : "no");
    else if (alarm.on && yes) stopAlarm();
    else say(yes ? "👍" : "👎");
  } else if (pose === "peace") {
    if (V6.lastSay) speak(V6.lastSay, /[\u0C80-\u0CFF]/.test(V6.lastSay) ? "kn-IN" : "en-IN");
  }
}
/* ---------------- GESTURE_LESSON_PATCH: guided lesson, one gesture at a time ---------------- */
const G_STEPS = [
  {pose: "open", ex: "Example: JARVIS is quiet and you want to ask something. Show your palm and he starts listening.", ic: "✋", nm: "Open palm", does: "I listen", tell: "Show me your open palm. All five fingers spread, palm facing the camera.", tip: "Hold your hand flat and still, fingers wide apart, about one arm away from the camera."},
  {pose: "fist", ex: "Example: JARVIS is talking too long. Make a fist and he stops.", ic: "✊", nm: "Fist", does: "I stop talking", tell: "Now make a fist and hold it.", tip: "Close all fingers tightly, thumb on the side, and keep it still."},
  {pose: "thumbs_up", ex: "Example: JARVIS asks, shall I send this WhatsApp message? Thumbs up sends it.", ic: "👍", nm: "Thumbs up", does: "Yes", tell: "Now thumbs up. Close your fingers and point your thumb to the ceiling.", tip: "Make a fist first, then lift only your thumb straight up."},
  {pose: "thumbs_down", ex: "Example: thumbs down says no and cancels it.", ic: "👎", nm: "Thumbs down", does: "No", tell: "Now thumbs down. Point your thumb to the floor.", tip: "Make a fist, then point only your thumb straight down."},
  {pose: "peace", ex: "Example: you missed what JARVIS said. Show peace and he says it again.", ic: "✌️", nm: "Peace sign", does: "I repeat my last answer", tell: "Now show a peace sign. Index and middle finger up, like the letter V.", tip: "Only two fingers up, the other fingers closed, palm facing the camera."},
  {pose: "point", ex: "Example: point just shows JARVIS your hand is there; it does nothing else here.", ic: "☝️", nm: "Point", does: "Just shows I see you", tell: "Last one. Point up with only your index finger.", tip: "Only the index finger up, all other fingers closed."},
];
const LESSON = {on: false, i: 0, tries: 0, waiting: true, passed: new Set(), to: 0, run: 0};
const LESSON_CMD = /\b(teach me (the |hand |my )?(hand )?gestures?|(gesture|hand|gestures) (lesson|tutorial|training)|how (do i|to) (use|do) (the )?(hand )?gestures?)\b/;
const LESSON_STOP = /\b(stop|skip|end|cancel|close|exit) (the |this )?(gesture |hand )?(lesson|tutorial|training)\b/;
function lessonBeep(ok) {
  try {
    const a = new (window.AudioContext || window.webkitAudioContext)(), o = a.createOscillator(), g = a.createGain();
    o.frequency.value = ok ? 880 : 330; g.gain.value = 0.12; o.connect(g); g.connect(a.destination);
    o.start(); o.stop(a.currentTime + (ok ? 0.18 : 0.3)); o.onended = () => a.close();
  } catch {}
}
function lessonCard(st, head) {                  // LESSON_EXAMPLES_PATCH: picture + how + example
  return `<span class="sign">${st.ic}</span>${st.nm} = ${st.does}<small>${head}</small>` +
    `<span class="how"><i>HOW:</i> ${st.tip}</span><span class="ex">💡 ${st.ex}</span>`;
}
function lessonShow(html, pass) { const el = $("gLesson"); if (el) { el.innerHTML = html; el.classList.toggle("pass", !!pass); } }
async function lessonStep() {
  const run = LESSON.run;
  if (!LESSON.on) return;
  if (LESSON.i >= G_STEPS.length) return lessonEnd(false);
  const st = G_STEPS[LESSON.i], retry = LESSON.tries > 0, text = retry ? "Try again. " + st.tip : st.tell;
  LESSON.waiting = true; clearTimeout(LESSON.to); drawModes();
  lessonShow(lessonCard(st, retry ? "Try again" : `${LESSON.i + 1} / ${G_STEPS.length}`));   // LESSON_EXAMPLES_PATCH
  say(`${st.ic} Step ${LESSON.i + 1} of ${G_STEPS.length}: ${text}`);
  await speak(text, "en-IN");                     // start the timer only after I finish speaking
  if (!LESSON.on || run !== LESSON.run) return;
  HAND.pose = "none"; HAND.since = Date.now(); LESSON.waiting = false;
  LESSON.to = setTimeout(() => lessonMiss(run), 15000);
}
function lessonMiss(run) {
  if (!LESSON.on || run !== LESSON.run || LESSON.waiting) return;
  lessonBeep(false);
  if (LESSON.tries === 0) { LESSON.tries = 1; return lessonStep(); }
  const st = G_STEPS[LESSON.i]; say(`⏭️ Skipped ${st.nm}. We can practise it later.`);
  LESSON.i++; LESSON.tries = 0; lessonStep();
}
function lessonPose(pose, held) {                 // called by handTick while the lesson runs (no actions happen)
  if (!LESSON.on || LESSON.waiting) return;
  const st = G_STEPS[LESSON.i];
  if (pose !== st.pose || held < (st.pose === "point" ? 600 : G_HOLD[st.pose] || 600)) return;
  LESSON.waiting = true; clearTimeout(LESSON.to); LESSON.passed.add(st.pose); lessonBeep(true);
  lessonShow(`<span class="sign">✅</span>Good! Passed<small>${st.ic} ${st.nm} = ${st.does}</small><span class="ex">💡 ${st.ex}</span>`, true);
  say(`✅ Good! Passed: ${st.ic} ${st.nm} = ${st.does}. 💡 ${st.ex}`); drawModes();
  const run = LESSON.run;
  speak("Good! Passed. " + st.ex, "en-IN").then(() => setTimeout(() => { if (LESSON.on && run === LESSON.run) { LESSON.i++; LESSON.tries = 0; lessonStep(); } }, 500));
}
async function lessonStart() {
  if (!V6.hand) await handOn();
  Object.assign(LESSON, {on: true, i: 0, tries: 0, waiting: true, passed: new Set(), run: LESSON.run + 1});
  $("handBox").classList.add("lesson");
  const m = "Gesture lesson. I will show you each hand sign. Do it in front of the camera and hold it until you hear a beep. Say stop the lesson any time.";
  say("✋ " + m); await speak(m, "en-IN");
  lessonStep();
}
function lessonEnd(stopped) {
  if (!LESSON.on) return;
  LESSON.on = false; LESSON.run++; clearTimeout(LESSON.to);
  $("handBox").classList.remove("lesson"); lessonShow("");
  store.set("jarvis.gestureLessonDone", true); drawModes();
  const m = stopped ? `Lesson stopped. You passed ${LESSON.passed.size} of ${G_STEPS.length}. Say teach me gestures to practise again.`
    : `Lesson done: you passed ${LESSON.passed.size} of ${G_STEPS.length}. ${LESSON.passed.size === G_STEPS.length ? "Great job!" : "Say teach me gestures to practise again."}`;
  say("🎓 " + m); speak(m, "en-IN");
}
function gestureGuide() {
  const rows = G_STEPS.map((st, k) => {
    const cur = LESSON.on && k === LESSON.i, ok = LESSON.on && LESSON.passed.has(st.pose);
    return `<div class="gr${cur ? " cur" : ""}${ok ? " ok" : ""}"><span>${st.ic}</span><em>${st.nm}</em><span>${st.does}</span></div>`;
  }).join("");
  return `<div class="gguide${V6.hand ? " on" : ""}"><div class="gt">✋ GESTURES${LESSON.on ? " · LESSON" : ""}</div>${rows}</div>`;
}
function handTick() {
  if (!V6.hand || !HAND.lm) return;
  const v = $("handVid");
  try {
    if (v.readyState >= 2) {
      const r = HAND.lm.detectForVideo(v, performance.now());
      const pose = r.landmarks && r.landmarks[0] ? classify(r.landmarks[0]) : "none";
      const now = Date.now();
      if (pose !== HAND.pose) { HAND.pose = pose; HAND.since = now; HAND.done = false; }
      $("handG").textContent = G_NAME[pose] || "Show your hand";
      const need = G_HOLD[pose];
      if (LESSON.on) lessonPose(pose, now - HAND.since);                 // GESTURE_LESSON_PATCH: practice only
      else if (need && !HAND.done && now - HAND.since >= need) { HAND.done = true; gesture(pose); }
    }
  } catch (e) { console.warn("hand:", e); }
  HAND.timer = setTimeout(handTick, 90);
}
async function handOn() {
  if (V6.hand) return true;
  $("handBox").classList.add("on"); $("handG").textContent = "Starting camera…";
  try {
    if (!HAND.lm) {
      const vision = await import(HV + "/vision_bundle.mjs");
      const files = await vision.FilesetResolver.forVisionTasks(HV + "/wasm");
      const opts = d => ({baseOptions: {modelAssetPath: "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task", delegate: d},
        runningMode: "VIDEO", numHands: 1, minHandDetectionConfidence: 0.6, minTrackingConfidence: 0.5});
      try { HAND.lm = await vision.HandLandmarker.createFromOptions(files, opts("GPU")); }
      catch { HAND.lm = await vision.HandLandmarker.createFromOptions(files, opts("CPU")); }
    }
    HAND.stream = await navigator.mediaDevices.getUserMedia({video: {facingMode: "user", width: {ideal: 320}, height: {ideal: 240}}, audio: false});
    const v = $("handVid"); v.srcObject = HAND.stream; await v.play();
  } catch (e) {
    console.error("gesture mode:", e); handOff();
    throw {message: /Permission|NotAllowed/i.test(String(e && (e.name || e.message))) ? "I need the camera. Allow the camera for JARVIS and try again." : "The camera or hand tracker could not start."};
  }
  V6.hand = true; HAND.pose = "none"; applyTheme(); drawModes(); handTick();
  return true;
}
function handOff() {
  if (LESSON.on) { LESSON.on = false; LESSON.run++; clearTimeout(LESSON.to); $("handBox").classList.remove("lesson"); }
  V6.hand = false; clearTimeout(HAND.timer);
  try { HAND.stream && HAND.stream.getTracks().forEach(t => t.stop()); } catch {}
  HAND.stream = null; $("handBox").classList.remove("on"); applyTheme(); drawModes();
}

/* ---------------- voice-only mode commands ---------------- */
function guestCmd(plain) {
  const t = " " + plain.replace(/[^a-z\u0C80-\u0CFF ]/g, " ") + " ";
  if (/ (owner|private) mode | only me /.test(t)) return false;
  if (!/ (guest|guests|gest|guess|gust|everyone|public) mode |ಗೆಸ್ಟ್ ಮೋಡ್/.test(t)) return null;
  return / (off|of|disable|disabled|stop|close|exit|end|deactivate) |ಆಫ್/.test(t) ? false : true;
}
function handCmd(plain) {
  const t = " " + plain.replace(/[^a-z\u0C80-\u0CFF ]/g, " ") + " ";
  if (!/ (hand|hands|gesture|gestures|jesture|gesturer|just your|gestured) (mode|mod|control|controls) |ಗೆಸ್ಚರ್ ಮೋಡ್/.test(t)) return null;
  return / (off|of|disable|disabled|stop|close|exit|end|deactivate) |ಆಫ್/.test(t) ? false : true;
}
const LEARN_VOICE = /\b(learn|record|save|register|remember|set ?up|train|recogni[sz]e)\b.*\b(my|owner'?s?|the owner)\s+voice\b/;
const FORGET_VOICE = /\b(forget|delete|remove|reset|clear|erase)\b.*\b(my|owner'?s?|the owner)\s+voice\b/;
const _handle = handle;
handle = async function (text, tapAt = 0) {
  const plain = String(text || "").toLowerCase().replace(/[.,!?।]+/g, "").replace(/^(hey |hi |ok )?jarvis[, ]*/, "").trim();
  const g = guestCmd(plain), hd = handCmd(plain);
  const lc = LESSON_CMD.test(plain), ls = LESSON.on && LESSON_STOP.test(plain);
  const modeCmd = lc || ls || g !== null || hd !== null || LEARN_VOICE.test(plain) || FORGET_VOICE.test(plain) || STUDY_ON.test(plain) || STUDY_OFF.test(plain);
  if (modeCmd && tapAt) {
    you(text); const m = "Modes change only by my owner's voice. Say it to me: “Hey JARVIS, …”.";
    say(m); speak(m, "en-IN"); return;
  }
  if (ls) { you(text); lessonEnd(true); return; }                   // GESTURE_LESSON_PATCH
  if (lc) {
    you(text);
    try { await lessonStart(); } catch (e) { say(e.message); speak(e.message, "en-IN"); }
    return;
  }
  if (g !== null) {
    you(text);
    if (g && !V6.owner) { const m = "Everyone can already use me, because I haven't learned your voice yet. Say: Hey JARVIS, learn my voice."; say(m); speak(m, "en-IN"); return; }
    V6.guest = g; store.set("jarvis.guest", g); applyTheme(); drawModes();
    const m = g ? "Guest mode is on. I will listen to everyone." : "Guest mode is off. I will only listen to you.";
    remember("event", m); say(m); speak(m, "en-IN"); return;
  }
  if (hd !== null) {
    you(text);
    if (!hd) { handOff(); say("Gesture mode off."); speak("Gesture mode off.", "en-IN"); return; }
    say("Starting gesture mode…");
    try {
      await handOn();
      const m = "Gesture mode on. Open palm: I listen. Fist: I stop. Thumbs up or down: yes or no. Peace sign: I repeat.";
      say(m);
      if (!store.get("jarvis.gestureLessonDone", false)) { await speak("Gesture mode on. First, a short lesson.", "en-IN"); lessonStart(); }   // GESTURE_LESSON_PATCH
      else speak("Gesture mode on. Say teach me gestures for a lesson.", "en-IN");
    } catch (e) { say(e.message); speak(e.message, "en-IN"); }
    return;
  }
  if (LEARN_VOICE.test(plain)) { you(text); return learnVoice(); }
  if (FORGET_VOICE.test(plain)) {
    you(text); V6.owner = null; store.set("jarvis.owner", null); V6.guest = false; store.set("jarvis.guest", false); applyTheme(); drawModes();
    const m = "I forgot your voice. Everyone can use me until you say: Hey JARVIS, learn my voice."; say(m); speak(m, "en-IN"); return;
  }
  return _handle(text, tapAt);
};

/* ---------------- modes panel + help ---------------- */
const _drawModes = drawModes;
drawModes = function () {
  _drawModes();
  const el = $("modes"); if (!el || typeof V6 === "undefined") return;
  const row = (on, name, val, warn) => `<div class="m ${warn ? "warn" : on ? "on" : ""}"><i></i>${name}<b>${val}</b></div>`;
  const lock = V6.enrolling ? row(true, "OWNER VOICE", "LEARNING…", true)
    : !V6.owner ? row(false, "OWNER VOICE", "NOT SET", true)
    : row(!V6.guest, "OWNER VOICE", V6.guest ? "GUEST" : "LOCKED");
  const extra = lock + row(V6.guest, "GUEST MODE", V6.guest ? "ON" : "OFF") + row(V6.hand, "GESTURE MODE", LESSON.on ? "LESSON" : V6.hand ? "ON" : "OFF") + gestureGuide() +
    row(V6.engine, "VOICE ENGINE", V6.engine ? "<span id=\"v6dot\"></span>ON-PHONE" : V6.engineFailed ? "BASIC" : "—", V6.engineFailed);
  const hint = el.querySelector(".hint");
  if (hint) { hint.insertAdjacentHTML("beforebegin", extra); hint.textContent = V6.owner ? "Say “guest mode on / off”, “gesture mode on / off”, “study mode on / off”." : "Say “Hey JARVIS, learn my voice” so only you can control me."; }
};
HELP.splice(1, 0,
  ["🛡️ OWNER VOICE", "“Hey JARVIS, learn my voice” once (3 short sentences). Then I only obey you. “Forget my voice” to remove it."],
  ["👥 GUEST MODE", "“Guest mode on”: everyone can use me (blue screen). “Guest mode off”: only you again."],
  ["✋ GESTURE MODE", "“Gesture mode on”: the front camera reads your hand (purple screen). Open palm = listen, fist = stop, 👍 / 👎 = yes / no, ✌️ = repeat. “Gesture mode off” to close."],
  ["🎓 GESTURE LESSON", "“Teach me gestures”: I teach each hand sign one by one and tell you when you pass. “Stop the lesson” to end it."]);

applyTheme(); drawModes();
