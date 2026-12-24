"""PHONE PAGE <-> ANDROID APP: when the page runs inside the JARVIS Android app (window.AndroidJarvis),
it uses the app's own voice, microphone, and opens apps / calls / WhatsApp by itself.
In a normal browser nothing changes. Makes a backup first."""
import shutil, time
from pathlib import Path

P = Path(r"E:\JARVIS\JARVIS_GitHub\jarvis_core.js")
MARK = "ANDROID_APP_BRIDGE"
t = P.read_text(encoding="utf-8")
if MARK in t:
    raise SystemExit("already patched")
shutil.copy2(P, P.with_name(f"jarvis_core_before_appbridge_{time.strftime('%Y%m%d_%H%M%S')}.js.bak"))


def rep(a, b):
    global t
    assert t.count(a) == 1, f"not found once: {a[:80]!r}"
    t = t.replace(a, b)


rep("const ANDROID = /android/i.test(navigator.userAgent);",
    "const ANDROID = /android/i.test(navigator.userAgent);\n"
    "const AJ = window.AndroidJarvis || null;   // ANDROID_APP_BRIDGE: set inside the JARVIS Android app")

# ---------- voice out ----------
rep("let speakId = 0;\nfunction stopSpeaking() {\n  speakId++;",
    "let speakId = 0;\nconst spokenWait = {};\nwindow.__ajSpoken = id => { if (spokenWait[id]) spokenWait[id](); };\n"
    "function stopSpeaking() {\n  try { AJ && AJ.stopSpeaking(); } catch {}\n  speakId++;")
rep("if (!voiceOn || !text || !window.speechSynthesis) return;", "if (!voiceOn || !text || (!window.speechSynthesis && !AJ)) return;")
rep("for (let t = 0; !voices.length && t < 15; t++)", "for (let t = 0; !AJ && !voices.length && t < 15; t++)")
rep('''  if (kn) lang = "kn-IN";
  const v = pickVoice(lang || "en-IN");
  const useCloud = kn && !(v && v.lang.toLowerCase().replace("_", "-").startsWith("kn"));''',
    '''  if (kn) lang = "kn-IN";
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
  const tl = kn ? "kn" : "en";''')
rep('      if (await cloudPiece(c, "kn")) continue;', '      if (await cloudPiece(c, tl)) continue;')
rep("      if (!knTipShown) { knTipShown = true;", "      if (kn && !knTipShown) { knTipShown = true;")
rep('''    await new Promise(res => {
      const u = new SpeechSynthesisUtterance(c);''', '''    if (!window.speechSynthesis) continue;
    await new Promise(res => {
      const u = new SpeechSynthesisUtterance(c);''')

# ---------- voice in ----------
rep('''function recStart() {
  if (!SR''', '''function recStart() {
  if (AJ) { if (listening && !recPaused) try { AJ.listen(true, kannada ? "kn-IN" : "en-IN"); } catch {} return; }
  if (!SR''')
rep('''function earPause(p) {
  recPaused = p;''', '''function earPause(p) {
  if (AJ) { recPaused = p; try { AJ.listen(!p && listening, kannada ? "kn-IN" : "en-IN"); } catch {} return; }
  recPaused = p;''')
rep('''function heardFinal(t) {''', '''window.__ajHeard = (t, fin) => { if (fin) heardFinal(t); else { $("heard").textContent = t; quickStop(t); } };
window.__ajHeardError = e => say(e === "permission" ? "Allow the microphone for JARVIS: phone Settings → Apps → JARVIS → Permissions → Microphone."
  : "This phone has no speech recognition. Install or update the Google app.");
window.__ajResume = () => { if (listening && !recPaused) recStart(); };
function heardFinal(t) {''')
rep('''function startEar() {
  if (!SR) return false;''', '''function startEar() {
  if (!SR && !AJ) return false;''')
rep('''  clearTimeout(restartT); try { rec && rec.abort(); } catch {}
  try { wakeLock''', '''  clearTimeout(restartT); try { rec && rec.abort(); } catch {}
  try { AJ && AJ.listen(false, "en-IN"); } catch {}
  try { wakeLock''')
rep('''  try { rec && recOn && rec.abort(); } catch {}
  drawModes();
}''', '''  try { rec && recOn && rec.abort(); } catch {}
  if (AJ && listening && !recPaused) try { AJ.listen(true, kn ? "kn-IN" : "en-IN"); } catch {}
  drawModes();
}''')

# ---------- doing things for real inside the app ----------
rep('''/* ================= STUDY MODE (green board, teacher pet) ================= */''',
    '''let pendingSend = null;
function appAction(o, action, reply, lang) {
  const kn = lang.startsWith("kn"), t = String(o.target || ""), m = String(o.message || "");
  try {
    switch (action) {
      case "youtube": AJ.youtube(t || "music"); return {reply: reply || "Opening YouTube.", opened: true};
      case "google": AJ.open("https://www.google.com/search?q=" + encodeURIComponent(t)); return {reply, opened: true};
      case "maps": AJ.open("https://www.google.com/maps/search/" + encodeURIComponent(t)); return {reply, opened: true};
      case "website": if (/^https:\\/\\//i.test(t)) { AJ.open(t); return {reply, opened: true}; } return null;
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

/* ================= STUDY MODE (green board, teacher pet) ================= */''')
rep('''  if (STOPWORDS.test(plain)) {''', '''  if (pendingSend && AJ && Date.now() < pendingSend.until) {
    const p = pendingSend;
    if (/^(yes|yeah|yep|ok|okay|send|send it|sure|do it|haan|ha|houdu|howdu|ಹೌದು|ಹಾ|ಕಳುಹಿಸು)\\b/.test(plain)) {
      pendingSend = null; you(text);
      const auto = AJ.whatsapp(p.phone, p.text);
      const r = auto ? `Sending to ${p.name}.` : `I opened the chat with ${p.name}. Tap send. To let me press send by myself, say: enable auto send.`;
      remember("event", `WhatsApp to ${p.name}: ${p.text} (${auto ? "sent" : "opened"})`); say(r); speak(r, "en-IN"); return;
    }
    if (/^(no|nope|cancel|don'?t|stop|illa|beda|ಬೇಡ|ಇಲ್ಲ)\\b/.test(plain)) { pendingSend = null; you(text); say("Okay, not sent."); speak("Okay, not sent.", "en-IN"); return; }
  }
  if (AJ && /\\b(enable|turn on|switch on|allow|start)\\s+(the\\s+)?auto\\s*-?\\s*send\\b/.test(plain)) {
    you(text); AJ.openAutoSendSettings();
    const m = "In this list, tap JARVIS auto send and switch it on. If it is greyed out: open App info for JARVIS, tap the three dots, choose Allow restricted settings, then try again.";
    say(m); speak(m, "en-IN"); return;
  }
  if (STOPWORDS.test(plain)) {''')
rep('''    } else if (action === "help") {
      showHelp(true); reply = "Here is everything I can do.";
    }''', '''    } else if (action === "help") {
      showHelp(true); reply = "Here is everything I can do.";
    } else if (action === "app" && !AJ) {
      reply = "I can open phone apps only in the JARVIS Android app.";
    }''')
rep('''    const links = actionLinks(o);
    const opened = showActions(links, tapAt);''', '''    let links = actionLinks(o), opened = false;
    if (AJ) { const r = appAction(o, action, reply, lang); if (r) { reply = r.reply || reply; opened = r.opened; $("act").innerHTML = ""; } }
    if (!opened) opened = showActions(links, tapAt);''')

# ---------- Gemini learns the new "app" action ----------
rep('''- call: target = exact saved contact name.
- reminder:''', '''- call: target = exact saved contact name.
- app: open an installed phone app by name (camera, settings, Spotify, calculator, gallery, clock...). target = the app name.
- reminder:''')

# ---------- help + start by itself inside the app ----------
rep('''  ["🔋 PHONE STATUS",''', '''  ["📱 ANDROID APP", "In the JARVIS app: “Open camera”, “Play Believer” and “Call Mom” happen by themselves. WhatsApp: JARVIS asks, you say yes, it sends (say “enable auto send” once)."],
  ["🔋 PHONE STATUS",''')
rep('''ACC = "45,255,122"; }
drawModes();''', '''ACC = "45,255,122"; }
drawModes();
if (AJ) setTimeout(() => { if ($("start").style.display !== "none") $("go").click(); }, 700);   // the app starts listening by itself''')
P.write_text(t, encoding="utf-8")
print("app bridge patched")
