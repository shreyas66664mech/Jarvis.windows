/* INSTALL_PATCH: "Get JARVIS" button — easy install for Android (APK), Windows PC (zip) and "install as app".
   Voice/typed: "download jarvis", "install jarvis", "get jarvis app" opens it. */
(() => {
  const V = { android: "1.12", pc: "1.12", web: "1.12", apple: "1.12" };
  const MACZIP = "mac/JARVIS_for_Mac.zip";
  const APK = "https://github.com/shreyas66664mech/JARVIS.siri/releases/latest/download/JARVIS.apk";
  const PC = "https://github.com/shreyas66664mech/Jarvis.windows/releases/download/v1.12/JARVIS_PC_v1.12.zip";
  const RELEASES = "https://github.com/shreyas66664mech/Jarvis.windows/releases/latest";
  const inApp = !!window.AJ;
  const ua = navigator.userAgent;
  const isAndroid = /Android/i.test(ua) && !window.JARVIS_APPLE, isIOS = /iPhone|iPad|iPod/i.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1) || !!(window.JARVIS_APPLE && JARVIS_APPLE.ios);
  const isMac = !isIOS && (/Macintosh/.test(ua) || !!(window.JARVIS_APPLE && JARVIS_APPLE.mac));
  let deferred = null;
  window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); deferred = e; refresh(); });

  const css = document.createElement("style");
  css.textContent = `
#getJ{position:fixed;right:14px;bottom:14px;z-index:9000;font:600 13px/1 system-ui,sans-serif;letter-spacing:.06em;
  color:#031018;background:linear-gradient(135deg,#4fe3ff,#2aa8ff);border:0;border-radius:22px;padding:11px 16px;
  box-shadow:0 0 18px rgba(79,227,255,.55);cursor:pointer}
#getJ:hover{filter:brightness(1.1)}
#getJBox{position:fixed;inset:0;z-index:9001;display:none;align-items:center;justify-content:center;background:rgba(0,8,14,.72);backdrop-filter:blur(4px)}
#getJBox.on{display:flex}
#getJBox .card{width:min(440px,92vw);max-height:90vh;overflow:auto;background:rgba(4,22,34,.96);border:1px solid rgba(79,227,255,.55);
  border-radius:14px;padding:18px 18px 12px;color:#cdefff;font:14px/1.45 system-ui,sans-serif;box-shadow:0 0 40px rgba(79,227,255,.25)}
#getJBox h3{margin:0 0 4px;color:#4fe3ff;letter-spacing:.12em;font-size:16px}
#getJBox .sub{opacity:.7;font-size:12px;margin-bottom:12px}
#getJBox .opt{display:flex;gap:12px;align-items:center;border:1px solid rgba(79,227,255,.25);border-radius:10px;padding:10px 12px;margin:8px 0}
#getJBox .opt.best{border-color:#4fe3ff;box-shadow:0 0 12px rgba(79,227,255,.25)}
#getJBox .ic{font-size:26px}
#getJBox .tx{flex:1}
#getJBox .tx b{color:#fff}
#getJBox .tx small{display:block;opacity:.7}
#getJBox a.btn,#getJBox button.btn{flex:none;text-decoration:none;color:#031018;background:#4fe3ff;border:0;border-radius:8px;padding:8px 12px;font-weight:700;cursor:pointer}
#getJBox .steps{font-size:12px;opacity:.85;margin:6px 0 0 4px}
#getJBox .x{float:right;background:none;border:0;color:#cdefff;font-size:20px;cursor:pointer}`;
  document.head.appendChild(css);

  const btn = document.createElement("button");
  btn.id = "getJ"; btn.textContent = "⬇ GET JARVIS";
  const box = document.createElement("div");
  box.id = "getJBox";
  document.body.append(btn, box);

  function refresh() {
    const pwa = deferred ? `<button class="btn" id="getJPwa">Install</button>`
      : `<span style="font-size:12px;opacity:.7">${isIOS ? "Share ⎋ → Add to Home Screen" : "Browser menu → Install app"}</span>`;
    box.innerHTML = `<div class="card">
      <button class="x" aria-label="Close">×</button>
      <h3>GET J.A.R.V.I.S.</h3>
      <div class="sub">Version ${V.web} for Android, Windows, iPhone, iPad and Mac. Free.</div>
      <div class="opt ${isAndroid ? "best" : ""}"><span class="ic">📱</span>
        <div class="tx"><b>Android app</b> <small>v${V.android} · 130 MB · contacts, calls, WhatsApp</small></div>
        <a class="btn" href="${APK}" download>Download APK</a></div>
      ${isAndroid ? `<div class="steps">After download: tap the file → allow "Install unknown apps" if asked → Install → Open.</div>` : ""}
      <div class="opt ${isIOS ? "best" : ""}"><span class="ic">🍎</span>
        <div class="tx"><b>iPhone and iPad</b> <small>v${V.apple} · no download, from Safari</small></div></div>
      ${isIOS ? `<div class="steps">1. Open this page in <b>Safari</b>.<br>2. Tap <b>Share</b>, then <b>Add to Home Screen</b>, then <b>Add</b>.<br>3. Open <b>JARVIS</b> from the Home Screen, tap ACTIVATE and allow the microphone.<br>4. Tap SETTINGS and add your name and your free Gemini key.</div>` : ""}
      <div class="opt ${isMac ? "best" : ""}"><span class="ic">🖥️</span>
        <div class="tx"><b>Mac helper</b> <small>v${V.apple} · lets JARVIS control your Mac</small></div>
        <a class="btn" href="${MACZIP}" download>Download</a></div>
      ${isMac ? `<div class="steps">1. Use this page in <b>Chrome</b>.<br>2. Unzip the helper and double-click <b>Start JARVIS for Mac.command</b>. If macOS blocks it: System Settings → Privacy &amp; Security → <b>Open Anyway</b>.<br>3. Say “Hey Jarvis, automation mode on”.</div>` : ""}
      <div class="opt ${!isAndroid && !isIOS && !isMac ? "best" : ""}"><span class="ic">💻</span>
        <div class="tx"><b>Windows PC (full control)</b> <small>v${V.pc} · Windows 10/11 · about 0.8 GB zip</small></div>
        <a class="btn" href="${PC}">Download</a></div>
      ${!isAndroid && !isIOS && !isMac ? `<div class="steps">Unzip → double-click <b>START JARVIS.exe</b> → paste your free Gemini key → say "Hey Jarvis".
        If Windows SmartScreen warns: More info → Run anyway. <a href="${RELEASES}" target="_blank" style="color:#4fe3ff">Release page</a></div>` : ""}
      <div class="opt ${isIOS ? "best" : ""}"><span class="ic">⚡</span>
        <div class="tx"><b>Install this website as an app</b> <small>works on any phone or PC, no download</small></div>
        ${pwa}</div>
    </div>`;
    box.querySelector(".x").onclick = close;
    const p = box.querySelector("#getJPwa");
    if (p) p.onclick = async () => { deferred.prompt(); await deferred.userChoice; deferred = null; refresh(); };
  }
  function open() { refresh(); box.classList.add("on"); }
  function close() { box.classList.remove("on"); }
  btn.onclick = open;
  box.addEventListener("click", e => { if (e.target === box) close(); });
  if (inApp) btn.style.display = "none";           // already inside the Android app
  window.JarvisInstall = { open, close, version: V };
  try {                                             // voice / typed: "download jarvis", "install jarvis app"
    if (typeof handle === "function") {
      const _h = handle;
      handle = async function (text) {
        if (/^(please\s+)?(download|install|get)\s+(the\s+)?jarvis(\s+app)?(\s+(for|on)\s+(pc|computer|laptop|phone|android|iphone|ipad|mac|macbook))?$/i.test(String(text || "").trim())) {
          open();
          try { speak("Here is how to install JARVIS on your phone, tablet or computer.", "en-IN"); } catch (e) {}
          return;
        }
        return _h.apply(this, arguments);
      };
    }
  } catch (e) {}
})();
