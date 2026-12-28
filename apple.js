/* J.A.R.V.I.S. for iPhone, iPad and Mac (version 1.12).
   Loaded on every device, but it does nothing unless the page runs on an Apple device.
   - iPhone / iPad: works as a Home Screen app. Opens apps with Apple's own links; Apple shows its own "Open?" question.
   - Mac: the same, and with the JARVIS Mac helper (mac/jarvis_mac.py) it also controls the Mac.
   The AI decides by MEANING which action you want, not by fixed sentences. */
(() => {
  const ua = navigator.userAgent, test = (location.hostname === "localhost" || location.hostname === "127.0.0.1") && new URLSearchParams(location.search).get("apple");
  const touchMac = /Macintosh/.test(ua) && navigator.maxTouchPoints > 1;          // iPads say they are a Mac
  const kind = test || (/iPhone|iPod/.test(ua) ? "iPhone" : /iPad/.test(ua) || touchMac ? "iPad" : /Macintosh/.test(ua) ? "Mac" : "");
  if (!kind || window.AJ) return;
  const MAC = kind === "Mac", IOS = !MAC;
  const HOME = window.navigator.standalone === true || matchMedia("(display-mode: standalone)").matches;
  const A = window.JARVIS_APPLE = {kind, mac: MAC, ios: IOS, home: HOME, browserOnly: IOS && !HOME};
  if (A.browserOnly) { const p = document.getElementById("petPick"); if (p) p.classList.remove("open"); }   // choose the robot later, in the Home Screen app
  document.title = "J.A.R.V.I.S.";
  document.documentElement.classList.add("apple", IOS ? "ios" : "mac");

  /* ---------- sound: JARVIS must not hear himself, and must stay loud while the microphone is on ---------- */
  try { if (navigator.audioSession) navigator.audioSession.type = "play-and-record"; } catch {}
  try {
    const md = navigator.mediaDevices, gum = md.getUserMedia.bind(md);
    md.getUserMedia = c => {
      if (c && c.audio && typeof c.audio === "object") c = {...c, audio: {...c.audio, echoCancellation: true}};
      return gum(c);
    };
  } catch {}
  try { speechSynthesis.pause = () => {}; } catch {}                                // Safari can stay silent after pause + resume

  /* ---------- look: notch, home bar, small screens ---------- */
  const css = document.createElement("style");
  css.textContent = `
html.ios #app{min-height:100dvh;padding:calc(10px + env(safe-area-inset-top)) calc(14px + env(safe-area-inset-right)) calc(74px + env(safe-area-inset-bottom)) calc(14px + env(safe-area-inset-left))}
html.ios #getJ{bottom:calc(14px + env(safe-area-inset-bottom));right:calc(14px + env(safe-area-inset-right))}
html.ios button,html.ios a{touch-action:manipulation;-webkit-tap-highlight-color:transparent}
html.ios .go{min-height:48px;font-size:14px}
#appleTip{margin:14px auto 0;max-width:460px;padding:10px 12px;border:1px solid var(--cy);border-radius:8px;background:rgba(79,227,255,.1);font-size:15px;text-align:left}
#appleTip b{color:var(--cy)}`;
  document.head.appendChild(css);

  const start = document.querySelector("#start p");
  if (start && IOS && !HOME) start.insertAdjacentHTML("afterend",
    `<div id="appleTip"><b>First put JARVIS on your Home Screen:</b> tap Share, then “Add to Home Screen”, then open JARVIS from there. ` +
    `Do this before you type your key, because the Home Screen app keeps its own settings.</div>`);

  /* ---------- opening apps on iPhone and iPad ---------- */
  const APPS = {
    whatsapp: "whatsapp://", instagram: "instagram://", youtube: "youtube://", spotify: "spotify://", facebook: "fb://", telegram: "tg://",
    snapchat: "snapchat://", netflix: "nflx://", gmail: "googlegmail://", chrome: "googlechrome://", "google maps": "comgooglemaps://",
    maps: "maps://", music: "music://", messages: "sms:", facetime: "facetime://", mail: "message://", calendar: "calshow://",
    photos: "photos-redirect://", notes: "mobilenotes://", reminders: "x-apple-reminderkit://", shortcuts: "shortcuts://", "app store": "itms-apps://",
    files: "shareddocuments://", phone: "mobilephone://", books: "ibooks://", podcasts: "podcasts://", linkedin: "linkedin://", zoom: "zoomus://", x: "twitter://"
  };
  const NICK = {gallery: "photos", "apple music": "music", sms: "messages", imessage: "messages", email: "mail", twitter: "x", "apple maps": "maps", "whats app": "whatsapp", insta: "instagram", appstore: "app store"};
  A.appLink = name => {
    let n = String(name || "").toLowerCase().replace(/\b(the|app|application|please)\b/g, " ").replace(/\s+/g, " ").trim();
    if (n === "app store" || n === "store" || /app store/i.test(name)) n = "app store";
    n = NICK[n] || n; return APPS[n] ? [n, APPS[n]] : null;
  };
  const q = encodeURIComponent, up = s => String(s).toUpperCase();
  const full = c => { const d = phone(c); return d.length >= 11 ? "+" + d : ""; };

  const _links = actionLinks;
  actionLinks = function (o) {
    const t = String(o.target || ""), m = String(o.message || ""), c = () => findContact(t);
    switch (o.action) {
      case "apple_app": { const a = A.appLink(t); return a ? [["↗ OPEN " + up(a[0]), a[1]]] : []; }
      case "shortcut": return t ? [["⚡ RUN SHORTCUT " + up(t), "shortcuts://run-shortcut?name=" + q(t)]] : [];
      case "sms": { const p = c(); return p && full(p) ? [["✉ MESSAGE " + up(p.name), "sms:" + full(p) + "&body=" + q(m)]] : []; }
      case "facetime": { const p = c(); return p && full(p) ? [["▣ FACETIME " + up(p.name), "facetime://" + full(p)]] : []; }
      case "mail": return [["✉ WRITE EMAIL", "mailto:" + (/@/.test(t) ? q(t).replace("%40", "@") : "") + "?body=" + q(m)]];
      case "maps": return [["⌖ OPEN MAPS", "https://maps.apple.com/?q=" + q(t)]];
      case "whatsapp": if (IOS) { const p = c(); return p && full(p) ? [["✉ SEND ON WHATSAPP TO " + up(p.name), "whatsapp://send?phone=" + full(p).slice(1) + "&text=" + q(m)]] : []; }
    }
    return _links(o);
  };

  /* A spoken order is not a tap, so Safari blocks new windows. App links may still open by themselves (Apple asks "Open?");
     the button stays on the screen for the times when Apple wants a tap. */
  const _show = showActions;
  A.go = href => { location.href = href; };
  showActions = function (list, tapAt) {
    const own = list.length && !/^https?:/i.test(list[0][1]);
    const r = _show(list, own ? 0 : tapAt);
    $("act").querySelectorAll("a").forEach(a => { if (!/^https?:/i.test(a.getAttribute("href"))) a.removeAttribute("target"); });
    if (own) { try { A.go(list[0][1]); } catch {} return false; }
    return r;
  };

  /* ---------- the AI learns what an Apple device can do ---------- */
  const PC = () => window.JARVIS_PC || {};
  const macOn = () => MAC && PC().on;
  const _inst = instructions;
  instructions = function (text) {
    let s = _inst(text).replace("on their phone", "on their " + kind)
      .replace(/- app: open an installed phone app[^\n]*\n/, "- app: open an installed app by name. target = the app name in English.\n");
    const more = `- sms: send an SMS / iMessage; also when the user just says text or message someone without naming an app. target = exact saved contact name, message = the text. The user presses send; never say it was sent.
- facetime: a FaceTime or video call. target = exact saved contact name.
- mail: write an email. target = the email address if given, message = the text.
- shortcut: run a shortcut from Apple's Shortcuts app. target = the shortcut name only.
` + (macOn() ? `- mac: control this Mac. target = one of the words below, message = its detail.
  app (message = app name), quit (message = app name), settings (message = wifi, bluetooth, display, sound, battery, notifications, privacy, wallpaper, storage, keyboard, general, update, dark_mode or light_mode),
  media (message = play_pause, next, previous, mute, unmute, volume_up, volume_down or volume:NUMBER), organize (message = downloads, desktop, documents, or undo),
  system (message = health, battery, lock, screenshot, brightness_up, brightness_down, sleep, restart, shut_down).
  Use mac (never app or health) whenever the user wants something done on this computer. Use restart or shut_down only when the user clearly asks for it now.
` : "");
    return s.replace("- reminder: reminders", more + "- reminder: reminders");
  };

  A.adapt = async function (o) {                                       // one understood action, made fit for this device
    const a = String(o.action || ""), t = String(o.target || "").trim();
    if (a === "app") {
      if (macOn()) return macDo({...o, target: "app", message: t});
      const hit = IOS && A.appLink(t);
      if (hit) return {...o, action: "apple_app", reply: `Opening ${hit[0]}.`, lang: "en-IN"};
      return {...o, action: "answer", lang: "en-IN", reply: MAC
        ? "To open Mac apps, start the JARVIS Mac helper and say: automation mode on."
        : `Apple doesn't let me open ${t || "that app"} directly. Make a shortcut called ${t || "that"} in the Shortcuts app, then say: run the shortcut ${t || ""}.`};
    }
    if (a === "mac") return macDo(o);
    if (/^(sms|facetime|call|whatsapp)$/.test(a)) {
      const c = findContact(t);
      if (!c || !full(c)) return {...o, action: "answer", lang: "en-IN", reply: `I don't have a phone number for ${t || "that person"}. Add it under CONTACTS first.`};
    }
    return o;
  };

  async function macDo(o) {
    const say = reply => ({action: "answer", reply, lang: "en-IN"});
    if (typeof V6 !== "undefined" && V6.guest) return say("In guest mode I don't control the Mac. Only my owner can, with guest mode off.");
    if (A.fromLink) return say("I don't control the Mac from a link. Say it to me here.");
    const p = PC();
    if (!p.on || !p.run) return say("Say “automation mode on” first, so I may control this Mac.");
    if (!p.conn && !(await p.ping())) return say(A.noHelper);
    try { return say((await p.run(o.target, o.message || "")).say || "Done."); }
    catch { p.conn = false; return say("The JARVIS Mac helper stopped answering."); }
  }
  A.noHelper = "I can't reach the JARVIS Mac helper. Start it from the JARVIS for Mac folder, and use Chrome, because Safari blocks this. If Chrome asks to reach apps on this device, allow it.";

  /* ---------- help ---------- */
  HELP.splice(1, 0, IOS
    ? ["🍎 " + up(kind), "“Open Spotify”, “message Mom I'm late”, “FaceTime Ravi”, “send Ravi hi on WhatsApp”, “write an email”, “run the shortcut torch”. Apple may ask “Open?”: tap Open. JARVIS listens only while it is open on the screen."]
    : ["🍎 MAC", "Start the JARVIS Mac helper, use Chrome, then say “automation mode on”: “open Safari”, “close Notes”, “volume 30”, “dark mode”, “tidy my downloads”, “lock the Mac”, “take a screenshot”, “how is my Mac doing”, “shut down the Mac”."]);
  if (IOS) window.addEventListener("pageshow", () => { try { if (typeof V6 !== "undefined" && V6.engine) VoiceEngine.resume(); } catch {} });
})();
