/* J.A.R.V.I.S. PHONE CORE v5
   Voice in/out (fixed for Android Chrome), Gemini brain, long-term memory, reminders + alarm,
   deadlines, daily briefing, proactive alerts, study mode (green teacher board), help.
   Everything is saved only in this browser (localStorage). */

/* ---------------- extra styles ---------------- */
(() => {
  const css = `
html.study{--red:#2dff7a;--acc:45,255,122;--dk1:10,110,50;--dk2:8,45,22;--dk3:10,140,60;--dk4:6,20,10}
.pnl:has(#modes){flex:none;min-height:0}
#modes{display:grid;gap:6px;font:600 12px var(--head);letter-spacing:.04em}
#modes .m{display:flex;align-items:center;gap:8px;padding:5px 8px;border:1px solid rgba(79,227,255,.22);border-radius:3px;background:rgba(3,16,24,.5)}
#modes .m i{width:9px;height:9px;border-radius:50%;background:#33424a;flex:none}
#modes .m.on i{background:#2dff7a;box-shadow:0 0 8px #2dff7a}
#modes .m.warn i{background:#ffb020;box-shadow:0 0 8px #ffb020}
#modes .m b{margin-left:auto;color:var(--cy);font-weight:700}
#modes .hint{font:600 11px var(--body);color:var(--dim);letter-spacing:0}
#alarmBox{position:fixed;left:50%;top:16px;transform:translateX(-50%);z-index:400;display:none;width:min(92vw,460px);padding:16px 18px;
  background:#1a0508;border:2px solid #ff2d3d;border-radius:8px;box-shadow:0 0 40px rgba(255,45,61,.6);text-align:center;animation:ring 1s infinite}
#alarmBox.on{display:block}
#alarmBox h3{margin:0 0 6px;font:700 18px var(--head);color:#ff6b75;letter-spacing:.12em}
#alarmBox p{margin:0 0 12px;font-size:18px}
#alarmBox button{min-height:48px;padding:8px 30px;background:#ff2d3d;color:#fff;border:0;border-radius:6px;font:700 15px var(--head);letter-spacing:.1em}
@keyframes ring{50%{box-shadow:0 0 70px rgba(255,45,61,.95)}}
#helpBox{position:fixed;inset:0;z-index:350;display:none;place-items:center;background:rgba(0,0,0,.75);padding:12px}
#helpBox.on{display:grid}
#helpBox>div{width:min(760px,100%);max-height:92vh;overflow:auto;background:#0a1220;border:1.5px solid var(--red);padding:16px}
#helpBox h2{margin:0 0 10px;font:700 16px var(--head);color:var(--cy);letter-spacing:.1em}
#helpBox .g{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}
#helpBox .g div{border:1px solid rgba(79,227,255,.25);padding:8px 10px;border-radius:4px}
#helpBox .g b{display:block;font:700 12px var(--head);color:var(--cy);margin-bottom:4px}
#helpBox .g span{display:block;color:var(--dim);font-size:14px}
#c{cursor:pointer}
iframe{color-scheme:normal}  /* stops the white box behind the pet on dark pages */
@media (max-width:900px){
  #board{left:2vw!important;top:1.5vh!important;width:96vw!important;height:63vh!important;border-width:6px!important;font-size:15px!important}
  #board .bhead{padding:8px 12px!important;gap:8px!important;font-size:11px!important}
  #board .q{padding:8px 12px 0!important}
  #board .steps{padding:10px 12px 30px!important}
  #board .txt,#board .fig{flex:1 1 100%!important;min-width:0!important}
  #board .three{height:230px!important}
  #teacher{left:0!important;top:66vh!important;width:100vw!important;height:33vh!important}
  #teacher iframe{left:auto!important;right:1vw!important;width:31vh!important;height:31vh!important;max-width:42vw!important;max-height:42vw!important}
  #teacher .bubble{left:3vw!important;right:auto!important;margin:0!important;top:1.5vh!important;max-width:56vw!important;font-size:14px!important;padding:10px 12px!important}
  #teacher .name{left:auto!important;right:1vw!important;width:42vw!important}
}`;
  const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s);
  document.body.insertAdjacentHTML("beforeend", `
<div id="alarmBox" role="alertdialog" aria-live="assertive"><h3>⏰ REMINDER</h3><p id="alarmText"></p>
  <button type="button" id="alarmStop">STOP</button><div class="note" style="margin-top:8px">or say “stop”</div></div>
<div id="helpBox" role="dialog" aria-modal="true"><div><h2>WHAT I CAN DO // SAY “HEY JARVIS” FIRST</h2><div class="g" id="helpGrid"></div>
  <div class="row" style="justify-content:flex-end;margin-top:12px"><button class="btn" id="helpClose" type="button">CLOSE</button></div></div></div>`);
})();

const wait = ms => new Promise(r => setTimeout(r, ms));
const ANDROID = /android/i.test(navigator.userAgent);
const AJ = window.AndroidJarvis || null;   // ANDROID_APP_BRIDGE: set inside the JARVIS Android app
const plainText = s => String(s || "").replace(/<[^>]+>/g, " ").replace(/\$+/g, "").replace(/\\[a-z]+/gi, " ").replace(/\s+/g, " ").trim();
function nowISO() {
  const d = new Date(), p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}
function when(ts) {
  const d = new Date(ts), days = Math.round((new Date(d).setHours(0, 0, 0, 0) - new Date().setHours(0, 0, 0, 0)) / 864e5);
  const day = days === 0 ? "today" : days === 1 ? "tomorrow" : "on " + d.toLocaleDateString("en-IN", {weekday: "long", day: "numeric", month: "long"});
  return day + " at " + d.toLocaleTimeString("en-IN", {hour: "numeric", minute: "2-digit"});
}

/* ---------------- the pet inside the sphere ---------------- */
function petMsg() {
  const mood = busy ? "working" : awake ? "awake" : "idle";
  try { $("pet").contentWindow.postMessage({embed: true, mood, spin: busy ? 2.2 : 0.6}, "*"); } catch {}
}
setInterval(petMsg, 500);

/* ================= VOICE OUT (fixed) =================
   - waits for the phone's voices to load (Android loads them late; before, JARVIS stayed silent)
   - long answers are spoken in short pieces (Chrome cuts long speech after ~15 s)
   - the microphone is paused while JARVIS talks, so it never hears itself */
let voices = [];
function loadVoices() { try { voices = speechSynthesis.getVoices() || []; } catch {} }
if (window.speechSynthesis) { loadVoices(); speechSynthesis.addEventListener?.("voiceschanged", loadVoices); }
function pickVoice(lang) {
  if (!voices.length) loadVoices();
  const want = lang.startsWith("kn") ? ["kn-IN", "kn"] : ["en-IN", "en-GB", "en-US", "en"];
  const female = /female|woman|zira|neerja|heera|swara|sapna|aria|jenny|samantha|google uk english female|veena|kajal|en-in-x-ena|en-in-x-ahp|kn-in-x-knf/i;
  for (const l of want) {
    const list = voices.filter(v => v.lang && v.lang.replace("_", "-").toLowerCase().startsWith(l.toLowerCase()));
    if (list.length) return list.find(v => female.test(v.name + " " + v.voiceURI)) || list.find(v => v.localService) || list[0];
  }
  return null;
}
function pieces(text) {
  const parts = text.match(/[^.!?।]+[.!?।]*\s*/g) || [text];
  const out = []; let cur = "";
  for (const p of parts) { if (cur && (cur + p).length > 170) { out.push(cur); cur = ""; } cur += p; }
  if (cur.trim()) out.push(cur);
  return out.flatMap(c => c.length <= 190 ? [c] : (c.match(/.{1,180}(\s|$)/g) || [c]));
}
/* KANNADA FIX: most phones have no Kannada voice installed, so Chrome stayed silent.
   Then JARVIS plays Google's online Kannada voice instead. */
let ttsAudio = null, knTipShown = false;
function cloudPiece(c, tl) {
  return new Promise(res => {
    const a = new Audio("https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=" + tl + "&q=" + encodeURIComponent(c));
    ttsAudio = a;
    let fin = false; const end = ok => { if (!fin) { fin = true; clearTimeout(wd); res(ok); } };
    const wd = setTimeout(() => end(true), 5000 + c.length * 160);
    a.onended = () => end(true); a.onerror = () => end(false);
    a.play().catch(() => end(false));
  });
}
let speakId = 0;
const spokenWait = {};
window.__ajSpoken = id => { if (spokenWait[id]) spokenWait[id](); };
function stopSpeaking() {
  try { AJ && AJ.stopSpeaking(); } catch {}
  speakId++; try { speechSynthesis.cancel(); } catch {} try { ttsAudio && ttsAudio.pause(); } catch {}
  if (speakingNow) { speakingNow = false; setTimeout(() => earPause(false), 200); }
}
const KEEP_EAR = !ANDROID;   // laptops can listen while talking; Android pauses the mic
async function speak(text, lang, keepEar = false) {
  text = String(text || "").replace(/[*_#`~]/g, "").replace(/https?:\/\/\S+/g, "").trim();
  if (!voiceOn || !text || (!window.speechSynthesis && !AJ)) return;
  const my = ++speakId;
  speakingNow = true; earPause(!keepEar);
  try { speechSynthesis.cancel(); } catch {}
  await wait(70);
  for (let t = 0; !AJ && !voices.length && t < 15; t++) { await wait(100); loadVoices(); }
  const kn = String(lang || "").startsWith("kn") || /[\u0C80-\u0CFF]/.test(text);
  if (kn) lang = "kn-IN";
  if (AJ) {                                   // the app's own phone voice
    const id = "s" + my + "_" + Date.now();
    const ok = await new Promise(res => {
      let fin = false; const end = v => { if (!fin) { fin = true; clearTimeout(wd); delete spokenWait[id]; res(v); } };
      spokenWait[id] = () => end(true);
      const wd = setTimeout(() => end(true), 4000 + text.length * 110);
      let started = false; try { started = AJ.speak(text, lang || "en-IN", id); } catch {}
      if (!started) end(false);
    });
    if (ok) { if (my === speakId) { speakingNow = false; setTimeout(() => { if (my === speakId) earPause(false); }, 250); } return; }
  }
  const v = pickVoice(lang || "en-IN");
  const useCloud = (kn && !(v && v.lang.toLowerCase().replace("_", "-").startsWith("kn"))) || (!!AJ && !voices.length);
  const tl = kn ? "kn" : "en";
  const keep = ANDROID ? null : setInterval(() => { try { if (speechSynthesis.speaking) { speechSynthesis.pause(); speechSynthesis.resume(); } } catch {} }, 9000);
  for (const c of pieces(text)) {
    if (my !== speakId) break;
    if (useCloud) {
      if (await cloudPiece(c, tl)) continue;
      if (my !== speakId) break;
      if (kn && !knTipShown) { knTipShown = true; say("I can't speak Kannada on this phone yet. Install the Kannada voice: Settings → Accessibility → Text-to-speech → Google → Install voice data → Kannada."); }
    }
    if (!window.speechSynthesis) continue;
    await new Promise(res => {
      const u = new SpeechSynthesisUtterance(c);
      if (v) { u.voice = v; u.lang = v.lang; } else u.lang = lang || "en-IN";
      u.rate = 1.03; u.pitch = 1.05;
      let fin = false; const end = () => { if (!fin) { fin = true; clearTimeout(wd); res(); } };
      const wd = setTimeout(end, 3500 + c.length * 110);
      u.onend = end; u.onerror = end;
      try { speechSynthesis.speak(u); } catch { end(); }
    });
  }
  clearInterval(keep);
  if (my === speakId) { speakingNow = false; setTimeout(() => { if (my === speakId) earPause(false); }, 250); }
}

/* ================= VOICE IN (fixed) =================
   - Android: one phrase at a time and restart (continuous mode repeats words there)
   - same sentence twice in a row is ignored
   - restarts by itself after silence, errors or when you come back to the page */
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let rec = null, recOn = false, recPaused = false, restartT = null, backoff = 250, lastFinal = "", lastFinalAt = 0;
function makeRec() {
  rec = new SR(); rec.continuous = !ANDROID; rec.interimResults = true; rec.maxAlternatives = 1;
  rec.onstart = () => { recOn = true; };
  rec.onresult = ev => {
    let interim = ""; backoff = 250;
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const r = ev.results[i], t = (r[0].transcript || "").trim();
      if (r.isFinal) heardFinal(t); else interim += t + " ";
    }
    if (interim.trim()) { $("heard").textContent = interim.trim(); quickStop(interim); }
  };
  rec.onerror = ev => {
    if (ev.error === "not-allowed" || ev.error === "service-not-allowed" || ev.error === "audio-capture") {
      listening = false; $("mic").classList.remove("on"); $("vl").textContent = "BLOCKED"; drawModes();
      say("I can't use the microphone. Allow the mic for this site in Chrome settings, or type your command.");
      status("TYPE A COMMAND");
    } else if (ev.error === "network") backoff = 2000;
  };
  rec.onend = () => {
    recOn = false;
    if (listening && !recPaused) { clearTimeout(restartT); restartT = setTimeout(recStart, backoff); }
  };
}
function recStart() {
  if (AJ) { if (listening && !recPaused) try { AJ.listen(true, kannada ? "kn-IN" : "en-IN"); } catch {} return; }
  if (!SR || !listening || recPaused || recOn || document.visibilityState === "hidden") return;
  if (!rec) makeRec();
  rec.lang = kannada ? "kn-IN" : "en-IN";
  try { rec.start(); } catch {}
}
function earPause(p) {
  if (AJ) { recPaused = p; try { AJ.listen(!p && listening, kannada ? "kn-IN" : "en-IN"); } catch {} return; }
  recPaused = p;
  if (p) { clearTimeout(restartT); try { rec && recOn && rec.abort(); } catch {} }
  else recStart();
}
window.__ajHeard = (t, fin) => { if (fin) heardFinal(t); else { $("heard").textContent = t; quickStop(t); } };
window.__ajHeardError = e => say(e === "permission" ? "Allow the microphone for JARVIS: phone Settings → Apps → JARVIS → Permissions → Microphone."
  : "This phone has no speech recognition. Install or update the Google app.");
window.__ajResume = () => { if (listening && !recPaused) recStart(); };
function heardFinal(t) {
  if (!t) return;
  const now = Date.now();
  if (t.toLowerCase() === lastFinal && now - lastFinalAt < 3000) return;
  lastFinal = t.toLowerCase(); lastFinalAt = now;
  $("heard").textContent = t;
  onPhrase(t);
}
const STOPWORDS = /^(?:(?:hey |ok )?jarvis[ ,]*)?(stop|stop it|stop the alarm|stop alarm|stop teaching|stop talking|quiet|be quiet|enough|okay stop|ok stop|shut up|cancel|ನಿಲ್ಲಿಸು|ಸ್ಟಾಪ್|bas|band karo)[.!]?$/i;
function quickStop(t) {
  const low = t.toLowerCase().trim();
  if (alarm.on && /\bstop\b|ನಿಲ್ಲಿಸು|ಸ್ಟಾಪ್/.test(low)) stopAlarm();
}
const WAKE = /(?:^|\b)(?:hey |hi |hai |ok |okay )?(?:jarvis|jarvi|jervis|jarvees|javis|charvis|jar vis|ಜಾರ್ವಿಸ್)\b[\s,.!?]*(.*)$/i;
function onPhrase(text) {
  const low = text.toLowerCase().trim();
  if (alarm.on && /\bstop\b|ನಿಲ್ಲಿಸು|ಸ್ಟಾಪ್|off/.test(low)) { stopAlarm(); return; }
  if ((study || lessonRun.on) && STUDY_OFF.test(low)) { handle(text); return; }   // no "Hey JARVIS" needed
  if (lessonRun.on && STOPWORDS.test(low)) { handle(text); return; }
  if (speakingNow) return;
  const m = text.match(WAKE);
  if (m) {
    const rest = m[1].trim();
    sleep(false);
    if (rest.replace(/[.,!?]/g, "").trim()) handle(rest);
    else { say("Yes, " + NAME() + "?"); speak("Yes?", "en-IN"); followUntil = Date.now() + 10000; status("LISTENING..."); }
    return;
  }
  if (Date.now() < followUntil) handle(text);
}

/* ---------------- screen stays awake while JARVIS listens ---------------- */
let wakeLock = null;
async function keepAwake() {
  try {
    if ("wakeLock" in navigator && !wakeLock && document.visibilityState === "visible" && listening) {
      wakeLock = await navigator.wakeLock.request("screen");
      wakeLock.addEventListener("release", () => { wakeLock = null; drawModes(); });
    }
  } catch {}
  drawModes();
}
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && listening) { keepAwake(); recStart(); }
});

/* ================= LONG-TERM MEMORY (this device) ================= */
let mem = store.get("jarvis.mem", []);
function remember(kind, text) {
  text = String(text || "").trim(); if (!text) return;
  mem.push({t: Date.now(), k: kind, x: text.slice(0, 500)});
  if (mem.length > 2000) mem = mem.slice(-2000);
  store.set("jarvis.mem", mem); drawModes();
}
const SKIPW = new Set("a an the is are was were i you me my your to of in on at for and or what where when how do did does it this that with about please jarvis hey tell show can could would will".split(" "));
const words = s => (String(s).toLowerCase().match(/[\p{L}\p{N}]+/gu) || []).filter(w => w.length > 1 && !SKIPW.has(w));
function searchMem(q, n = 6) {
  const qw = words(q); if (!qw.length) return [];
  const now = Date.now();
  return mem.map(m => {
    const mw = words(m.x); let s = 0;
    for (const w of qw) if (mw.some(x => x === w || (w.length > 3 && (x.startsWith(w) || w.startsWith(x)) && x.length > 3))) s++;
    if (!s) return null;
    return [s + (m.k === "note" || m.k === "deadline" ? 1.5 : 0) + 1 / (1 + (now - m.t) / 864e5), m];
  }).filter(Boolean).sort((a, b) => b[0] - a[0]).slice(0, n)
    .map(([, m]) => `[${m.k}, ${new Date(m.t).toLocaleString("en-IN")}] ${m.x}`);
}
const notes = () => mem.filter(m => m.k === "note");

/* ================= REMINDERS + ALARM ================= */
let rems = store.get("jarvis.rems", []);
let deadlines = store.get("jarvis.dl", []);
function addRem(text, due) { rems.push({id: Date.now() + Math.random(), text, due}); store.set("jarvis.rems", rems); drawModes(); }
setInterval(() => {
  const now = Date.now(), due = rems.filter(r => r.due <= now);
  if (!due.length) return;
  rems = rems.filter(r => r.due > now); store.set("jarvis.rems", rems); drawModes();
  due.forEach(r => { if (now - r.due < 6 * 3600e3) ring(r.text + (now - r.due > 120000 ? " (missed while I was closed)" : "")); });
}, 1000);
const alarm = {on: false, text: "", start: 0, id: 0};
let actx = null;
function beep(f = 880, ms = 170) {
  try {
    actx = actx || new (window.AudioContext || window.webkitAudioContext)();
    const o = actx.createOscillator(), g = actx.createGain();
    o.type = "square"; o.frequency.value = f; g.gain.value = .12; o.connect(g); g.connect(actx.destination);
    o.start(); o.stop(actx.currentTime + ms / 1000);
  } catch {}
}
function notify(title, body) {
  try { if (window.Notification && Notification.permission === "granted" && document.visibilityState === "hidden") new Notification(title, {body}); } catch {}
}
async function ring(text) {
  if (alarm.on) { alarm.text += ", and " + text; $("alarmText").textContent = alarm.text; return; }
  const my = ++alarm.id; Object.assign(alarm, {on: true, text, start: Date.now()});
  $("alarmText").textContent = text; $("alarmBox").classList.add("on"); drawModes();
  sleep(false); notify("⏰ JARVIS reminder", text); remember("alert", "Reminder rang: " + text);
  while (alarm.on && alarm.id === my && Date.now() - alarm.start < 180000) {
    try { navigator.vibrate && navigator.vibrate([400, 150, 400, 150, 400]); } catch {}
    for (let i = 0; i < 4 && alarm.on; i++) { beep(i % 2 ? 660 : 880); await wait(330); }
    if (!alarm.on || alarm.id !== my) break;
    await speak("Reminder. " + alarm.text + ". Say stop to turn it off.", "en-IN", KEEP_EAR);
    for (let i = 0; i < 50 && alarm.on && alarm.id === my; i++) await wait(100);
  }
  if (alarm.on && alarm.id === my) { alarm.on = false; $("alarmBox").classList.remove("on"); say("The alarm turned itself off after 3 minutes."); drawModes(); }
}
function stopAlarm() {
  if (!alarm.on) return;
  alarm.on = false; alarm.id++; stopSpeaking(); $("alarmBox").classList.remove("on"); drawModes();
  say("Alarm stopped."); speak("Okay, alarm stopped.", "en-IN");
}
$("alarmStop").addEventListener("click", stopAlarm);
function addDeadline(title, due) {
  deadlines.push({title, due}); deadlines = deadlines.filter(d => d.due > Date.now() - 864e5); store.set("jarvis.dl", deadlines);
  remember("deadline", `Deadline: ${title} ${when(due)}`);
  const left = due - Date.now();
  if (left > 864e5 + 120000) addRem("Tomorrow: " + title, due - 864e5);
  if (left > 3600e3 + 120000) addRem("In one hour: " + title, due - 3600e3);
  addRem("Now: " + title, due);
}

/* ================= PROACTIVE ALERTS ================= */
function proactive(text) {
  remember("alert", text); say("⚠ " + text);
  if (!alarm.on && !lessonRun.on && !busy && listening) speak(text, "en-IN");
}
let batt = null;
if (navigator.getBattery) navigator.getBattery().then(b => {
  batt = b; const warned = new Set();
  b.addEventListener("chargingchange", () => {
    const v = Math.round(b.level * 100);
    proactive(b.charging ? `Charger connected. Battery at ${v} percent.` : `Charger unplugged. You are on battery now, at ${v} percent.`);
    if (b.charging) warned.clear();
  });
  b.addEventListener("levelchange", () => {
    const v = Math.round(b.level * 100);
    if (b.charging) return;
    for (const l of [5, 10, 20]) if (v <= l && !warned.has(l)) {
      [5, 10, 20].filter(x => x >= l).forEach(x => warned.add(x));
      proactive(l > 5 ? `Battery is low, ${v} percent. Please plug in the charger.` : `Battery critical, ${v} percent. Plug in now.`);
      break;
    }
  });
}).catch(() => {});
addEventListener("offline", () => proactive("Internet connection lost. I need the internet to think."));
addEventListener("online", () => proactive("Internet is back. I'm fully online."));
async function healthText() {
  const out = [];
  if (batt) out.push(`Battery is at ${Math.round(batt.level * 100)} percent${batt.charging ? " and charging" : ""}`);
  out.push(navigator.onLine ? "internet is connected" + (navigator.connection && navigator.connection.effectiveType ? ` (${navigator.connection.effectiveType.toUpperCase()})` : "") : "there is no internet");
  if (navigator.deviceMemory) out.push(`this phone has about ${navigator.deviceMemory} gigabytes of memory`);
  try { const e = await navigator.storage.estimate(); out.push(`my saved data uses ${(e.usage / 1e6).toFixed(1)} megabytes`); } catch {}
  return out.join(", ") + ".";
}

/* ================= DAILY BRIEFING ================= */
const WMO = {0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy", 51: "light drizzle", 53: "drizzle",
  55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain", 80: "rain showers", 81: "rain showers", 82: "heavy showers", 95: "thunderstorms", 96: "thunderstorms", 99: "thunderstorms"};
async function weatherText() {
  try {
    let lat, lon, city = "";
    let granted = false;
    try { granted = (await navigator.permissions.query({name: "geolocation"})).state === "granted"; } catch {}
    const pos = granted ? await new Promise(r => navigator.geolocation.getCurrentPosition(r, () => r(null), {timeout: 6000, maximumAge: 36e5})) : null;
    if (pos) { lat = pos.coords.latitude; lon = pos.coords.longitude; }
    else { const g = await (await fetch("https://get.geojs.io/v1/ip/geo.json")).json(); lat = g.latitude; lon = g.longitude; city = g.city || ""; }
    const w = await (await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&current=temperature_2m,weather_code&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto&forecast_days=1`)).json();
    const c = w.current, d = w.daily, rain = (d.precipitation_probability_max || [0])[0] || 0;
    return `${city ? "In " + city + " it" : "Outside it"} is ${Math.round(c.temperature_2m)} degrees, ${WMO[c.weather_code] || "mixed weather"}, today between ${Math.round(d.temperature_2m_min[0])} and ${Math.round(d.temperature_2m_max[0])} degrees${rain >= 30 ? `, with a ${rain} percent chance of rain` : ""}.`;
  } catch { return ""; }
}
async function briefingText() {
  const d = new Date(), h = d.getHours();
  const out = [`${h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"}, ${NAME()}. It is ${d.toLocaleDateString("en-IN", {weekday: "long", day: "numeric", month: "long"})}, ${d.toLocaleTimeString("en-IN", {hour: "numeric", minute: "2-digit"})}.`];
  const w = await weatherText(); if (w) out.push(w);
  if (batt) out.push(`Your battery is at ${Math.round(batt.level * 100)} percent${batt.charging ? " and charging" : ""}.`);
  const today = rems.filter(r => new Date(r.due).toDateString() === d.toDateString());
  if (today.length) out.push(`You have ${today.length} reminder${today.length > 1 ? "s" : ""} today: ` + today.slice(0, 4).map(r => `${r.text} at ${new Date(r.due).toLocaleTimeString("en-IN", {hour: "numeric", minute: "2-digit"})}`).join(", ") + ".");
  const dl = deadlines.filter(x => x.due > Date.now() && x.due < Date.now() + 7 * 864e5).sort((a, b) => a.due - b.due);
  if (dl.length) out.push("Upcoming deadlines: " + dl.slice(0, 4).map(x => `${x.title} ${when(x.due)}`).join("; ") + ".");
  const last = [...mem].reverse().find(m => m.k === "event");
  if (last) out.push(`Last time, you asked me: ${last.x.split(" -> ")[0]}.`);
  return out.join(" ");
}

/* ================= THE BRAIN (Gemini) ================= */
const live = /weather|news|today|tonight|tomorrow|latest|score|price|rate|stock|match|temperature|ಹವಾಮಾನ|ಸುದ್ದಿ/i;
const GMODELS = ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.6-flash"];
async function gemini(prompt, {search = false, json = true, models = GMODELS, think = "minimal", temp = 0.6, system = "", timeout = 12000} = {}) {
  if (!gkey) throw {message: "Add your Gemini API key in SETTINGS first."};
  let lastErr = "Gemini is busy. Please try again.";
  for (const m of models) {
    for (const th of [think, null]) {
      const body = {contents: [{role: "user", parts: [{text: prompt}]}], generationConfig: {temperature: temp}};
      if (system) body.systemInstruction = {parts: [{text: system}]};
      if (th) body.generationConfig.thinkingConfig = {thinkingLevel: th};
      if (search) body.tools = [{google_search: {}}]; else if (json) body.generationConfig.responseMimeType = "application/json";
      let r, j;
      const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), timeout);
      try {
        r = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent",
          {method: "POST", headers: {"Content-Type": "application/json", "x-goog-api-key": gkey}, body: JSON.stringify(body), signal: ctl.signal});
        j = await r.json();
      } catch (e) {
        clearTimeout(timer);
        lastErr = ctl.signal.aborted ? "The network is slow. Please say it again." : "No internet connection.";
        if (ctl.signal.aborted) break;               // stuck model: try the next one
        throw {message: lastErr};
      }
      clearTimeout(timer);
      if (r.ok) return ((j.candidates && j.candidates[0] && j.candidates[0].content && j.candidates[0].content.parts) || []).map(p => p.text || "").join("");
      lastErr = (j && j.error && j.error.message) || ("Gemini error " + r.status);
      if (r.status === 400 && th) continue;
      if (r.status === 400 || r.status === 401 || r.status === 403) throw {message: "Gemini refused the request: " + lastErr};
      if (r.status === 429) throw {message: "Gemini limit reached for now. Try again in a minute."};
      break;
    }
  }
  throw {message: lastErr};
}
function parseJSON(text) {
  const mm = String(text || "").match(/\{[\s\S]*\}/); if (!mm) return null;
  const raw = mm[0];
  try { return JSON.parse(raw.replace(/(?<!\\)((?:\\\\)*)\\(?!u[0-9a-fA-F]{4})(?=[a-zA-Z]{2,})/g, "$1\\\\")); } catch {}
  try { return JSON.parse(raw); } catch { return null; }
}
function instructions(text) {
  const names = contacts.map(c => c.name).join(", ") || "none saved";
  const nts = notes().slice(-15).map(n => "- " + n.x).join("\n") || "none";
  const rel = searchMem(text, 5).join("\n") || "none";
  return `You are ${BOT()}, the personal voice assistant of ${NAME()} on their phone, inspired by Iron Man's JARVIS: warm, witty, brief, loyal.
The user speaks English, Kannada, or Kannada mixed with English (Kanglish, possibly in Latin letters). Understand all of them.
If the request is Kannada or mixed, reply in natural spoken Kannada (Kannada script) and set lang "kn-IN"; otherwise reply in English, lang "en-IN".
Replies are spoken aloud: 1-3 short sentences, no markdown, no emojis, no lists.
Time now: ${nowISO()} (${new Date().toLocaleDateString("en-IN", {weekday: "long"})}).
Saved contacts: ${names}.
SAVED NOTES (things the user asked you to remember):
${nts}
RELEVANT LONG-TERM MEMORY:
${rel}
Recent talk:
${history.slice(-6).join("\n") || "(none)"}

Return ONLY one JSON object:
{"reply":"what JARVIS says","lang":"en-IN or kn-IN","action":"...","target":"","message":"","when":""}
Actions:
- answer: just reply (questions, chat, maths, facts).
- youtube: target = song or video search words ("Play Believer"; "open YouTube" -> target "music").
- google: target = search words.
- website: target = full https URL.
- maps: target = place or route.
- whatsapp / instagram: target = exact saved contact name, message = the message. The user taps the button to send it; never say it was sent.
- call: target = exact saved contact name.
- app: open an installed phone app by name (camera, settings, Spotify, calculator, gallery, clock...). target = the app name.
- reminder: reminders, alarms and timers. target = what to remind (e.g. "drink water"); when = the local time it should ring, "YYYY-MM-DDTHH:MM:SS", computed from Time now ("in 10 minutes" = now plus 10 minutes; "at 6" = the next 6 o'clock).
- reminders: message "list" to list them, "clear" to delete them all. reply "".
- note: the user asks you to remember something. target = the fact in clear words. message "clear" = forget all notes.
- recall: the user asks about the past or saved things: what they did, asked, studied or saved before. target = the question. reply "".
- deadline: an exam, assignment, due date or event. target = short title; when = due time "YYYY-MM-DDTHH:MM:SS" (09:00 if no time given).
- briefing: "good morning", "briefing", "what's my day like". reply "".
- health: phone status, battery, internet. reply "".
- help: "what can you do", list of commands.
If a needed contact is not saved, use action "answer" and ask the user to add it under CONTACTS.

User said: ${text}`;
}
async function brain(text) {
  const p = instructions(text);
  let out = null;
  if (live.test(text)) { try { out = parseJSON(await gemini(p, {search: true})); } catch {} }
  if (!out) { const t = await gemini(p); out = parseJSON(t) || {reply: t.trim() || "Done.", action: "answer"}; }
  return out;
}
const RECALL = "You are JARVIS. Answer the user's question about the past using ONLY the memories below. If they don't contain the answer, say you don't remember that yet. One to three short spoken sentences, no markdown.";
async function recall(q) {
  const hits = searchMem(q, 12).join("\n") || "none";
  const recent = mem.filter(m => m.k === "event").slice(-8).map(m => `[${new Date(m.t).toLocaleString("en-IN")}] ${m.x}`).join("\n");
  try { return (await gemini(`MEMORIES:\n${hits}\nRECENT COMMANDS:\n${recent}\nNOW: ${nowISO()}\nQUESTION: ${q}`, {json: false, system: RECALL, temp: .2})).trim() || "I don't remember that yet."; }
  catch (e) { return "Sorry, I couldn't search my memory. " + (e.message || ""); }
}

/* ================= ACTIONS (phones only open apps on a tap) ================= */
const digits = s => String(s || "").replace(/\D/g, "");
function phone(c) { let d = digits(c.phone); if (d.length === 10) d = "91" + d; return d; }
function findContact(name) {
  const n = String(name || "").toLowerCase().trim(); if (!n) return null;
  return contacts.find(c => c.name.toLowerCase() === n) || contacts.find(c => c.name.toLowerCase().includes(n) || n.includes(c.name.toLowerCase()));
}
function actionLinks(o) {
  const t = String(o.target || ""), m = String(o.message || ""), q = encodeURIComponent, L = [];
  switch (o.action) {
    case "youtube": L.push(["▶ PLAY ON YOUTUBE", "https://www.youtube.com/results?search_query=" + q(t || "music")]); break;
    case "google": L.push(["⌕ SEARCH GOOGLE", "https://www.google.com/search?q=" + q(t)]); break;
    case "maps": L.push(["⌖ OPEN MAPS", "https://www.google.com/maps/search/" + q(t)]); break;
    case "website": if (/^https:\/\//i.test(t)) L.push(["↗ OPEN " + t.replace(/^https:\/\//i, "").split("/")[0].toUpperCase(), t]); break;
    case "whatsapp": { const c = findContact(t); if (c && phone(c).length >= 11) L.push(["✉ SEND ON WHATSAPP TO " + c.name.toUpperCase(), "https://wa.me/" + phone(c) + "?text=" + q(m)]); break; }
    case "instagram": { const c = findContact(t); if (c && c.ig) L.push(["✉ INSTAGRAM " + c.name.toUpperCase() + " (message copied)", "https://ig.me/m/" + q(c.ig.replace(/^@/, "")), m]); break; }
    case "call": { const c = findContact(t); if (c && phone(c).length >= 11) L.push(["☎ CALL " + c.name.toUpperCase() + " (+" + phone(c) + ")", "tel:+" + phone(c)]); break; }
  }
  return L;
}
function showActions(list, tapAt) {
  $("act").innerHTML = list.map(([label, href], i) =>
    `<a class="go" href="${esc(href)}" target="_blank" rel="noopener" data-i="${i}">${esc(label)}</a>`).join("");
  $("act").querySelectorAll("a").forEach(a => a.addEventListener("click", () => {
    const copy = list[+a.dataset.i][2];
    if (copy && navigator.clipboard) navigator.clipboard.writeText(copy).catch(() => {});
  }));
  // typed commands come from a tap, so the app can open straight away
  if (list.length && tapAt && Date.now() - tapAt < 4500) {
    const [, href, copy] = list[0];
    if (copy && navigator.clipboard) navigator.clipboard.writeText(copy).catch(() => {});
    if (href.startsWith("tel:")) location.href = href; else window.open(href, "_blank", "noopener");
    return true;
  }
  return false;
}

let pendingSend = null;
function appAction(o, action, reply, lang) {
  const kn = lang.startsWith("kn"), t = String(o.target || ""), m = String(o.message || "");
  try {
    switch (action) {
      case "youtube": AJ.youtube(t || "music"); return {reply: reply || "Opening YouTube.", opened: true};
      case "google": AJ.open("https://www.google.com/search?q=" + encodeURIComponent(t)); return {reply, opened: true};
      case "maps": AJ.open("https://www.google.com/maps/search/" + encodeURIComponent(t)); return {reply, opened: true};
      case "website": if (/^https:\/\//i.test(t)) { AJ.open(t); return {reply, opened: true}; } return null;
      case "app": { const name = AJ.openApp(t); return {reply: name ? (kn ? `${name} ತೆರೆಯುತ್ತಿದ್ದೇನೆ.` : `Opening ${name}.`) : `I couldn't find an app called ${t} on this phone.`, opened: true}; }
      case "call": { const c = findContact(t); if (!c || phone(c).length < 11) return null; AJ.call("+" + phone(c)); return {reply: kn ? `${c.name} ಅವರಿಗೆ ಕರೆ ಮಾಡುತ್ತಿದ್ದೇನೆ.` : `Calling ${c.name}.`, opened: true}; }
      case "instagram": { const c = findContact(t); if (!c || !c.ig) return null;
        try { m && navigator.clipboard && navigator.clipboard.writeText(m).catch(() => {}); } catch {}
        AJ.open("https://ig.me/m/" + encodeURIComponent(c.ig.replace(/^@/, "")));
        return {reply: `Opening Instagram chat with ${c.name}. The message is copied, just paste it.`, opened: true}; }
      case "whatsapp": { const c = findContact(t); if (!c || phone(c).length < 11) return null;
        pendingSend = {name: c.name, phone: phone(c), text: m || "hi", until: Date.now() + 25000};
        return {reply: kn ? `${c.name} ಅವರಿಗೆ "${pendingSend.text}" ಕಳುಹಿಸಲೇ? ಹೌದು ಅಥವಾ ಬೇಡ ಹೇಳಿ.` : `Should I send "${pendingSend.text}" to ${c.name} on WhatsApp? Say yes or no.`, opened: true}; }
    }
  } catch (e) { console.error(e); }
  return null;
}

/* ================= STUDY MODE (green board, teacher pet) ================= */
const LESSON_PROMPT = `You are ${BOT()} in STUDY MODE: a brilliant, friendly teacher for a student (physics, mathematics, chemistry, biology, any subject). You teach on a black chalkboard while speaking out loud, like a great teacher in class: start from the idea, build intuition, then solve step by step, then give the final answer and one quick tip.
The student may speak English, Kannada, or Kannada mixed with English. Board text is always English (formulas are universal). "say" is spoken aloud: natural spoken English, or Kannada script if the student asked in Kannada (then "lang" is "kn-IN", else "en-IN").
Return ONLY one JSON object:
{"title":"short topic title","lang":"en-IN or kn-IN",
 "steps":[{"say":"1-3 short spoken sentences for this step (no LaTeX, say formulas in words)",
   "board":"what the teacher writes: short HTML (<b>, <i>, <ul><li>, <br>) with maths in LaTeX: inline $...$, display $$...$$",
   "svg":"OPTIONAL clean 2D diagram as inline <svg viewBox=...> (white/yellow/cyan strokes on transparent background, labelled, no scripts), or empty string",
   "scene":"OPTIONAL 3D model object (format below) only when 3D really helps, or null"}],
 "answer":"final answer in one line (may contain $LaTeX$)",
 "summary":["3 to 5 short key points (may contain $LaTeX$)"],
 "summary_say":"a spoken 1-2 sentence recap (no LaTeX)"}
3D scene format (y is up, coordinates within about -5..5):
{"camera":[x,y,z],"objects":[{"type":"sphere","pos":[x,y,z],"r":0.5,"color":"#ffcc00","label":"Sun"},{"type":"box","pos":[x,y,z],"size":[w,h,d],"color":"#4fe3ff"},{"type":"cylinder","pos":[x,y,z],"r":0.3,"h":2,"color":"#..."},{"type":"cone","pos":[x,y,z],"r":0.4,"h":1,"color":"#..."},{"type":"torus","pos":[x,y,z],"r":1,"tube":0.1,"color":"#..."},{"type":"plane","pos":[x,y,z],"size":[w,d],"color":"#..."},{"type":"arrow","from":[x,y,z],"to":[x,y,z],"color":"#ff4b57","label":"F"},{"type":"line","points":[[x,y,z],[x,y,z]],"color":"#ffffff"},{"type":"curve","fn":"y = 0.5*x*x - 2","from":-3,"to":3,"color":"#4fe3ff"}],
 "motion":[{"target":0,"kind":"orbit","center":[0,0,0],"radius":3,"speed":1},{"target":1,"kind":"spin","speed":1},{"target":2,"kind":"oscillate","axis":"y","amplitude":1,"speed":2},{"target":3,"kind":"projectile","v":[3,6,0],"g":9.8,"loop":true}]}
"target" is the index in "objects". "fn" uses x and JavaScript Math syntax.
Rules: 3 to 6 steps. Be correct; double-check calculations. Keep each "say" short. Use units. At most two 3D scenes, only when they add real value.`;
let study = store.get("jarvis.study", false);
const STUDY_ON = /\b(study|studying|teacher|teaching)\s+mode\s+(on|start|activate)\b|\b(start|open|turn on|activate)\s+(the\s+)?(study|studying)\s+mode\b|ಸ್ಟಡಿ ಮೋಡ್ ಆನ್/i;
const STUDY_OFF = /\b(study|studying|studies|studdy|stady|teacher|teaching)\s*(mode|mod|mood|more|board)\s*(off|of|stop|close|exit|end|band|ಆಫ್)\b|\b(study|studying)\s+(off|stop|close|exit|end)\b|\b(stop|close|exit|end|turn off|switch off|quit)\s+(the\s+)?(study|studying|teacher)(\s*(mode|mod|board))?\b|\b(close|exit)\s+(the\s+)?board\b|ಸ್ಟಡಿ\s*ಮೋಡ್\s*ಆಫ್/i;
const bs = {study: false, lesson: null, lesson_id: 0, lesson_step: 0, lesson_status: "", lesson_question: ""};
const lessonRun = {on: false, token: 0};
function boardState() { bs.study = study; try { window.StudyBoard && StudyBoard.update(bs); } catch (e) { console.error(e); } }
function setStudy(on) {
  study = on; store.set("jarvis.study", on);
  document.documentElement.classList.toggle("study", on);
  ACC = on ? "45,255,122" : "255,45,61";
  if (!on) { stopLesson(); bs.lesson_status = ""; }
  boardState(); drawModes();
}
async function teachLesson(q) {
  const my = ++lessonRun.token; lessonRun.on = true; drawModes();
  Object.assign(bs, {lesson_status: "thinking", lesson_question: q}); boardState();
  speak("Let me think about that.", "en-IN");
  let L = null;
  try {
    L = parseJSON(await gemini("Student's question: " + q, {system: LESSON_PROMPT, models: ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.1-flash-lite"], think: "low", temp: .4, timeout: 45000}));
  } catch (e) { if (my === lessonRun.token) { say("I couldn't prepare the lesson. " + (e.message || "")); } }
  if (my !== lessonRun.token) return;
  if (!L || !Array.isArray(L.steps) || !L.steps.length) {
    lessonRun.on = false; bs.lesson_status = bs.lesson ? "done" : ""; boardState(); drawModes();
    speak("Sorry, I could not prepare the lesson. Please ask again.", "en-IN"); return;
  }
  L.question = q; const lang = String(L.lang || "en-IN");
  Object.assign(bs, {lesson: L, lesson_id: bs.lesson_id + 1, lesson_step: 0, lesson_status: "teaching"}); boardState();
  say("Teaching: " + (L.title || q));
  remember("study", `Studied: ${L.title || q} (question: ${q}). Answer: ${plainText(L.answer)}`);
  for (let i = 0; i < L.steps.length; i++) {
    if (my !== lessonRun.token) return;
    bs.lesson_step = i; boardState();
    await speak(L.steps[i].say, lang, KEEP_EAR);
    if (my !== lessonRun.token) return;
    await wait(900);                                   // a short pause: you can say "stop" here
  }
  if (my !== lessonRun.token) return;
  bs.lesson_status = "done"; boardState();
  say("Answer: " + plainText(L.answer));
  await speak((lang.startsWith("kn") ? "" : "To summarise. ") + (L.summary_say || ""), lang);
  if (my === lessonRun.token) { lessonRun.on = false; drawModes(); followUntil = Date.now() + 20000; }
}
function stopLesson() {
  lessonRun.token++; lessonRun.on = false; stopSpeaking();
  bs.lesson_status = bs.lesson ? "done" : ""; boardState(); drawModes();
}

/* ================= MODES PANEL (display only: change modes by voice) ================= */
function drawModes() {
  const el = $("modes"); if (!el) return;
  const row = (on, name, val, warn) => `<div class="m ${warn ? "warn" : on ? "on" : ""}"><i></i>${name}<b>${val}</b></div>`;
  el.innerHTML =
    row(listening, "VOICE LINK", listening ? "ON" : "OFF") +
    row(study, "STUDY MODE", study ? (lessonRun.on ? "TEACHING" : "ON") : "OFF") +
    row(alarm.on, "ALARM", alarm.on ? "RINGING" : "—", alarm.on) +
    row(rems.length > 0, "REMINDERS", rems.length) +
    row(mem.length > 0, "MEMORY", mem.length + " ITEMS") +
    row(kannada, "LANGUAGE", kannada ? "ಕನ್ನಡ" : "ENGLISH") +
    row(!!wakeLock, "SCREEN AWAKE", wakeLock ? "YES" : "NO") +
    `<div class="hint">Say “study mode on / off”, “Kannada mode”, “English mode”.</div>`;
}

/* ================= HELP ================= */
const HELP = [
  ["💬 TALK", "Ask anything: maths, science, facts. English or ಕನ್ನಡ."],
  ["📚 STUDY MODE", "“Study mode on”, then ask a question. Teacher JARVIS explains on a green board with formulas, diagrams and 3D. “Study mode off” to close."],
  ["⏰ REMINDERS", "“Remind me in 10 minutes to drink water”, “Set a timer for 5 minutes”. Rings until you say “stop” (3 min max)."],
  ["📅 DEADLINES", "“My assignment is due Friday at 5 pm”. Reminds you a day before, an hour before and on time."],
  ["🧠 MEMORY", "“Remember that my locker code is 42”, “What did I study yesterday?”, “What did I ask you last time?”"],
  ["☀️ BRIEFING", "Every day the first time you open me, or say “good morning”: weather, battery, reminders, deadlines."],
  ["⚠️ ALERTS", "I tell you by myself when the charger is plugged in or out, the battery is low, or the internet drops."],
  ["▶ APPS", "“Play Believer”, “Search Google for…”, “Open maps to the airport”, “Send Mom hi on WhatsApp”, “Call Mom”."],
  ["📱 ANDROID APP", "In the JARVIS app: “Open camera”, “Play Believer” and “Call Mom” happen by themselves. WhatsApp: JARVIS asks, you say yes, it sends (say “enable auto send” once)."],
  ["🔋 PHONE STATUS", "“How is my phone?” for battery, internet and storage."],
  ["🗣️ LANGUAGE", "“Kannada mode” / “English mode”. Say “stop” to make me quiet."]
];
function showHelp(on) {
  $("helpGrid").innerHTML = HELP.map(([a, b]) => `<div><b>${a}</b><span>${esc(b)}</span></div>`).join("");
  $("helpBox").classList.toggle("on", on);
}
$("helpClose").addEventListener("click", () => showHelp(false));

/* ================= HANDLING A COMMAND ================= */
const HIDE = /^(go|go back|close|hide|hide dashboard|close dashboard|go back to listening|ಹೋಗು)$/i;
const STOPJ = /^(stop jarvis|jarvis stop|exit jarvis|quit jarvis|shut ?down jarvis|close jarvis)$/i;
async function handle(text, tapAt = 0) {
  text = String(text || "").trim(); if (!text) return;
  const plain = text.toLowerCase().replace(/[.,!?।]+/g, "").replace(/^(hey |hi |ok )?jarvis[, ]*/, "").trim();
  // instant local commands (no internet needed)
  if (alarm.on && /\bstop\b|ನಿಲ್ಲಿಸು/.test(plain)) { stopAlarm(); return; }
  if (STUDY_OFF.test(plain)) { you(text); setStudy(false); say("Study mode off."); speak("Study mode off.", "en-IN"); return; }
  if (pendingSend && AJ && Date.now() < pendingSend.until) {
    const p = pendingSend;
    if (/^(yes|yeah|yep|ok|okay|send|send it|sure|do it|haan|ha|houdu|howdu|ಹೌದು|ಹಾ|ಕಳುಹಿಸು)\b/.test(plain)) {
      pendingSend = null; you(text);
      const auto = AJ.whatsapp(p.phone, p.text);
      const r = auto ? `Sending to ${p.name}.` : `I opened the chat with ${p.name}. Tap send. To let me press send by myself, say: enable auto send.`;
      remember("event", `WhatsApp to ${p.name}: ${p.text} (${auto ? "sent" : "opened"})`); say(r); speak(r, "en-IN"); return;
    }
    if (/^(no|nope|cancel|don'?t|stop|illa|beda|ಬೇಡ|ಇಲ್ಲ)\b/.test(plain)) { pendingSend = null; you(text); say("Okay, not sent."); speak("Okay, not sent.", "en-IN"); return; }
  }
  if (AJ && /\b(enable|turn on|switch on|allow|start)\s+(the\s+)?auto\s*-?\s*send\b/.test(plain)) {
    you(text); AJ.openAutoSendSettings();
    const m = "In this list, tap JARVIS auto send and switch it on. If it is greyed out: open App info for JARVIS, tap the three dots, choose Allow restricted settings, then try again.";
    say(m); speak(m, "en-IN"); return;
  }
  if (STOPWORDS.test(plain)) { if (lessonRun.on) stopLesson(); else stopSpeaking(); say("Okay."); followUntil = Date.now() + 8000; return; }
  if (busy) return;
  you(text); sleep(false); showHelp(false);
  if (STOPJ.test(plain)) { say("Goodbye, " + NAME() + "."); await speak("Goodbye.", "en-IN"); stopEar(); sleep(true); status("OFFLINE // TAP VOICE LINK"); return; }
  if (HIDE.test(plain)) { say("Standing by. Say “Hey JARVIS” when you need me."); status("STANDING BY"); sleep(true); return; }
  if (STUDY_ON.test(plain)) { setStudy(true); const m = "Study mode on. Ask me any question and I will teach you on the board."; say(m); await speak(m, "en-IN"); followUntil = Date.now() + 20000; return; }
  if (/\b(kannada|ಕನ್ನಡ)\s*(mode|ಮೋಡ್)\b|^speak (in )?kannada$/.test(plain)) { setLang(true); say("ಕನ್ನಡ ಮೋಡ್ ಆನ್."); speak("ಸರಿ, ಈಗ ಕನ್ನಡದಲ್ಲಿ ಮಾತನಾಡಿ.", "kn-IN"); return; }
  if (/\benglish\s+mode\b|^speak (in )?english$/.test(plain)) { setLang(false); say("English mode on."); speak("English mode on.", "en-IN"); return; }
  if (/^(what can you do|help|show (me )?(all )?commands|list (all )?commands)$/.test(plain)) { showHelp(true); const m = "Here is everything I can do."; say(m); speak(m, "en-IN"); return; }
  if (study) { followUntil = Date.now() + 30000; return teachLesson(text); }

  busy = true; status("PROCESSING"); $("act").innerHTML = ""; petMsg();
  try {
    const o = /^(good (morning|afternoon|evening)|(morning )?briefing|daily briefing|what'?s my day( like)?|what is my day( like)?|what'?s up today)( jarvis)?$/.test(plain) ? {action: "briefing"}
      : /^(what did i|what was i|what have i|when did i|did i|what do you remember|do you remember|what do you know about me)\b/.test(plain) ? {action: "recall", target: text}
      : await brain(text) || {};
    const action = String(o.action || "answer"), target = String(o.target || "").trim(), lang = String(o.lang || "en-IN");
    let reply = String(o.reply || "").trim();
    busy = false; status(listening ? "LISTENING..." : "READY"); petMsg();
    const due = Date.parse(o.when || "");
    if (action === "reminder") {
      if (due && due > Date.now() - 5000) { addRem(/^(timer|a timer|countdown)?$/i.test(target) ? "Time is up" : target, Math.max(due, Date.now() + 1000)); reply = reply || `Okay, I'll remind you ${when(due)}.`; }
      else reply = "Sorry, I didn't get the time. Say for example: remind me in 10 minutes to drink water.";
    } else if (action === "reminders") {
      if (/clear|delete|remove/.test(String(o.message))) { rems = []; store.set("jarvis.rems", rems); reply = "All reminders deleted."; }
      else reply = rems.length ? "Your reminders: " + rems.sort((a, b) => a.due - b.due).slice(0, 6).map(r => `${r.text} ${when(r.due)}`).join("; ") + "." : "You have no reminders.";
    } else if (action === "note") {
      if (/clear|forget|delete/.test(String(o.message))) { mem = mem.filter(m => m.k !== "note"); store.set("jarvis.mem", mem); reply = "Okay, I forgot all your notes."; }
      else { remember("note", target); reply = reply || "Got it, I'll remember that."; }
    } else if (action === "recall") {
      busy = true; status("SEARCHING MEMORY"); reply = await recall(target || text); busy = false; status(listening ? "LISTENING..." : "READY");
    } else if (action === "deadline") {
      if (due && due > Date.now()) { addDeadline(target || "deadline", due); reply = `Got it. ${target} is due ${when(due)}. I'll remind you a day before and an hour before.`; }
      else reply = "Sorry, I didn't understand the date. Say for example: my assignment is due on Friday at 5 pm.";
    } else if (action === "briefing") {
      busy = true; status("BRIEFING"); reply = await briefingText(); busy = false; status(listening ? "LISTENING..." : "READY");
    } else if (action === "health") {
      reply = await healthText();
    } else if (action === "help") {
      showHelp(true); reply = "Here is everything I can do.";
    } else if (action === "app" && !AJ) {
      reply = "I can open phone apps only in the JARVIS Android app.";
    }
    reply = reply || "Done.";
    history.push(`User: ${text} | JARVIS: ${reply}`); if (history.length > 12) history.shift();
    remember("event", `${text} -> ${action}${target ? " " + target : ""}${action === "answer" || action === "recall" ? "" : " (" + reply.slice(0, 120) + ")"}`);
    let links = actionLinks(o), opened = false;
    if (AJ) { const r = appAction(o, action, reply, lang); if (r) { reply = r.reply || reply; opened = r.opened; $("act").innerHTML = ""; } }
    if (!opened) opened = showActions(links, tapAt);
    if (links.length && !opened) reply += lang.startsWith("kn") ? " ಕೆಳಗಿನ ಬಟನ್ ಒತ್ತಿ." : " Tap the button below.";
    say(reply);
    await speak(reply, lang);
  } catch (e) {
    busy = false; petMsg();
    const msg = "I couldn't reach my AI core. " + ((e && e.message) || "");
    say(msg); status(listening ? "LISTENING..." : "READY"); speak(msg, "en-IN");
  }
  followUntil = Date.now() + 10000;
}
$("f").addEventListener("submit", e => { e.preventDefault(); const t = $("typed").value; $("typed").value = ""; handle(t, Date.now()); });
$("c").addEventListener("click", () => { if (speakingNow) { if (lessonRun.on) stopLesson(); else stopSpeaking(); } });
// tap the dark area around the board to make the teacher stop talking (study mode stays on)
document.addEventListener("click", e => { if (e.target && e.target.id === "studyDim" && lessonRun.on) stopLesson(); });

/* ---------------- mic on/off, language, voice ---------------- */
function startEar() {
  if (!SR && !AJ) return false;
  listening = true; recPaused = false; recStart(); keepAwake(); drawModes(); return true;
}
function stopEar() {
  listening = false; $("mic").classList.remove("on"); $("vl").textContent = "OFFLINE";
  clearTimeout(restartT); try { rec && rec.abort(); } catch {}
  try { AJ && AJ.listen(false, "en-IN"); } catch {}
  try { wakeLock && wakeLock.release(); } catch {}
  drawModes();
}
function toggleEar() {
  if (listening) { stopEar(); status("VOICE LINK OFF"); return; }
  if (startEar()) { $("mic").classList.add("on"); $("vl").textContent = "ONLINE"; status("LISTENING..."); }
  else say("This browser can't listen. Open the page in Chrome, or type your command.");
}
function setLang(kn) {
  kannada = kn; store.set("jarvis.kannada", kannada);
  $("lang").textContent = kannada ? "LANGUAGE: ಕನ್ನಡ" : "LANGUAGE: ENGLISH";
  try { rec && recOn && rec.abort(); } catch {}
  if (AJ && listening && !recPaused) try { AJ.listen(true, kn ? "kn-IN" : "en-IN"); } catch {}
  drawModes();
}
$("mic").addEventListener("click", toggleEar);
$("lang").addEventListener("click", () => setLang(!kannada));
$("hush").addEventListener("click", () => {
  voiceOn = !voiceOn; store.set("jarvis.voice", voiceOn);
  $("hush").textContent = voiceOn ? "VOICE: ON" : "VOICE: OFF"; if (!voiceOn) stopSpeaking();
});
$("lang").textContent = kannada ? "LANGUAGE: ಕನ್ನಡ" : "LANGUAGE: ENGLISH";
$("hush").textContent = voiceOn ? "VOICE: ON" : "VOICE: OFF";

/* ---------------- start screen ---------------- */
$("go").addEventListener("click", async () => {
  // unlock sound and speech on phones: this must happen inside the tap
  try { const u = new SpeechSynthesisUtterance(" "); u.volume = 0; speechSynthesis.speak(u); } catch {}
  try { actx = actx || new (window.AudioContext || window.webkitAudioContext)(); actx.resume(); } catch {}
  try { if (window.Notification && Notification.permission === "default") Notification.requestPermission().catch(() => {}); } catch {}
  $("start").style.display = "none";
  if (startEar()) { $("mic").classList.add("on"); $("vl").textContent = "ONLINE"; status("LISTENING..."); }
  else status("TYPE A COMMAND");
  sleep(false); boardState();
  const today = new Date().toDateString();
  if (gkey && store.get("jarvis.lastBrief", "") !== today) {
    store.set("jarvis.lastBrief", today);
    status("BRIEFING"); const b = await briefingText(); say(b); status(listening ? "LISTENING..." : "READY");
    await speak(b, "en-IN");
  } else {
    say("J.A.R.V.I.S. online. Say “Hey JARVIS” or type a command."); speak("JARVIS online.", "en-IN");
  }
  followUntil = Date.now() + 10000;
});

/* ---------------- settings ---------------- */
function openSettings() { $("sname").value = uname; $("skey").value = gkey; window.jarvisNames && jarvisNames.open(); $("sdlg").classList.add("open"); }
$("setB").addEventListener("click", openSettings);
$("setB2").addEventListener("click", openSettings);
$("sclose").addEventListener("click", () => $("sdlg").classList.remove("open"));
$("sf").addEventListener("submit", e => {
  e.preventDefault();
  const wrong = window.jarvisNames ? jarvisNames.save($("sname").value.trim(), $("sbot").value.trim()) : "";
  if (wrong) { $("serr").textContent = wrong; return; }
  uname = $("sname").value.trim(); gkey = $("skey").value.trim();
  store.set("jarvis.name", uname); store.set("jarvis.gkey", gkey);
  $("uname").textContent = (uname || "BOSS").toUpperCase();
  $("brainT").textContent = gkey ? "ONLINE" : "NEEDS KEY";
  $("sdlg").classList.remove("open"); say("Settings saved.");
});

/* ---------------- contacts ---------------- */
function drawContacts() {
  $("clist").innerHTML = contacts.length ? contacts.map((c, i) =>
    `<div class="crow"><span><b>${esc(c.name)}</b> · ${esc(c.phone || "no phone")}${c.ig ? " · @" + esc(c.ig) : ""}</span>
     <button class="btn" type="button" data-del="${i}">REMOVE</button></div>`).join("") : `<p class="note">No contacts yet.</p>`;
  $("clist").querySelectorAll("[data-del]").forEach(b => b.addEventListener("click", () => { contacts.splice(+b.dataset.del, 1); store.set("jarvis.contacts", contacts); drawContacts(); }));
}
$("openC").addEventListener("click", () => { drawContacts(); $("cdlg").classList.add("open"); $("cname").focus(); });
$("closeC").addEventListener("click", () => $("cdlg").classList.remove("open"));
$("cdlg").addEventListener("click", e => { if (e.target === $("cdlg")) $("cdlg").classList.remove("open"); });
$("cf").addEventListener("submit", e => {
  e.preventDefault();
  const name = $("cname").value.trim(); if (!name) return;
  contacts = contacts.filter(c => c.name.toLowerCase() !== name.toLowerCase());
  contacts.push({name, phone: $("cphone").value.trim(), ig: $("cig").value.trim().replace(/^@/, "")});
  store.set("jarvis.contacts", contacts); ["cname", "cphone", "cig"].forEach(i => $(i).value = ""); drawContacts();
});

/* ---------------- first paint ---------------- */
$("brainT").textContent = gkey ? "ONLINE" : "NEEDS KEY";
if (!gkey) $("startnote").textContent = "First time here? Tap SETTINGS below and add your name and Gemini API key.";
if (!SR) $("startnote").textContent += " Voice: use Chrome for “Hey JARVIS”.";
if (study) { document.documentElement.classList.add("study"); ACC = "45,255,122"; }
drawModes();
if (AJ) setTimeout(() => { if ($("start").style.display !== "none") $("go").click(); }, 700);   // the app starts listening by itself
