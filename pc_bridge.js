/* J.A.R.V.I.S. PC AUTOMATION from the website.
   A website can't touch Windows by itself, so it talks to the small JARVIS bridge program
   (windows/web_bridge.py) running on the same computer at 127.0.0.1:8770 — never over the internet.
   "Automation mode on / off" — by the owner's VOICE only (typed mode commands are refused).
   With automation on: "open notepad", "volume 30", "dark mode", "organise my downloads", "lock the computer",
   "take a screenshot", "run my hello script", "how is my computer doing"... */
(() => {
  const BR = "http://127.0.0.1:8770";
  const PC = {on: store.get("jarvis.pcauto", false), conn: false, name: "", perm: "", lastPing: 0};

  async function ping() {
    PC.lastPing = Date.now();
    try {
      const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 2000);
      const j = await (await fetch(BR + "/status", {signal: ctl.signal, targetAddressSpace: "loopback"})).json(); clearTimeout(t);
      PC.conn = !!j.ok; PC.name = j.pc || ""; PC.perm = j.automation || "";
      if (PC.conn && !PC.gotBook && window.JARVIS_BOOK) {           // the pen-drive contacts, once per visit
        PC.gotBook = true;
        try { const c = await (await fetch(BR + "/contacts", {targetAddressSpace: "loopback"})).json(); if (c.ok && c.contacts) JARVIS_BOOK.add(c.contacts, "pc"); } catch {}
      }
    } catch { PC.conn = false; }
    drawModes(); return PC.conn;
  }
  setInterval(() => { if (PC.on) ping(); }, 15000);
  if (PC.on) setTimeout(ping, 1500);

  async function pcDo(action, target) {
    const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 150000);
    try {
      const r = await fetch(BR + "/do", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({action, target}), signal: ctl.signal, targetAddressSpace: "loopback"});
      return await r.json();
    } finally { clearTimeout(t); }
  }

  function autoCmd(plain) {
    const t = " " + plain.replace(/[^a-z\u0C80-\u0CFF ]/g, " ").replace(/\s+/g, " ") + " ";
    if (/ (allow|enable|give) (the )?(automation|full control|computer control|pc control) /.test(t)) return true;
    if (/ (block|disable) (the )?(automation|full control|computer control|pc control) /.test(t)) return false;
    if (!/ (automation|automatic|pc control|computer control|full control)( mode| mod)? |ಆಟೋಮೇಷನ್/.test(t)) return null;
    if (!/ (on|off|of|start|stop|enable|disable|activate|deactivate|close|exit|end)( |$)|ಆನ್|ಆಫ್/.test(t)) return null;
    return / (off|of|stop|disable|deactivate|close|exit|end) |ಆಫ್/.test(t) ? false : true;
  }

  const PCWORDS = /\b(open|launch|start|run|close)\b|\b(volume|mute|unmute|louder|quieter|softer|pause|resume|next (song|track|video)|previous (song|track|video)|skip)\b|\b(dark|light) (mode|theme)\b|\bsettings?\b|\b(wi-?fi|bluetooth|brightness|battery|cpu|ram|memory usage|health)\b|\b(organi[sz]e|tidy|clean up|sort)\b|\b(lock|screenshot|screen shot)\b|\bscripts?\b|\b(computer|laptop|pc|system)\b/i;
  const NOT_PC = /youtube|whatsapp|instagram|google|website|\.com|\bsearch\b|study mode|guest mode|gesture mode|automation|learn my voice|remind|alarm|timer/i;
  const PROMPT = `You turn one spoken request into a Windows computer action for JARVIS. Reply with JSON only:
{"action": "...", "target": "..."}
Actions:
- app: open an installed program. target = the program name only (e.g. "notepad", "calculator", "spotify", "vs code", "file explorer").
- settings: target = dark_mode, light_mode, or a page: wifi, bluetooth, display, sound, battery_saver, notifications, update, apps, privacy, wallpaper, storage, mouse, keyboard, night_light, focus, camera, microphone, time, about.
- media: target = play_pause, next, previous, stop, mute, volume_up, volume_down, or "volume:NUMBER".
- organize: tidy a folder by file type. target = downloads, desktop, documents, pictures, music, videos, a full path, or "undo".
- script: run one of the owner's scripts. target = script name, or "list".
- system: target = health (CPU / memory / how the computer is doing), battery, lock, screenshot, brightness_up, brightness_down.
- none: anything else (questions, chat, websites, YouTube, messages, reminders, study, shutting down).
Request: `;

  async function tryPC(text) {
    const plain = String(text || "").toLowerCase().replace(/^(hey |hi |ok )?jarvis[, ]*/, "").trim();
    if (!PCWORDS.test(plain) || NOT_PC.test(plain)) return false;
    let cmd = null;
    try { cmd = parseJSON(await gemini(PROMPT + JSON.stringify(plain), {temp: 0, timeout: 12000})); } catch (e) { return false; }
    if (!cmd || !cmd.action || cmd.action === "none") return false;
    you(text);
    if (V6.guest) { const m = "In guest mode I don't control the computer. Only my owner can, with guest mode off."; say(m); speak(m, "en-IN"); return true; }
    if (!PC.conn && !(await ping())) {
      const m = "I can't reach the JARVIS bridge on this computer. Start “Start Website Bridge” from the pen drive or the windows folder. If it is running, click the lock icon next to the address and allow apps on this device, then try again.";
      say(m); speak(m, "en-IN"); return true;
    }
    status("WORKING ON YOUR PC");
    let r;
    try { r = await pcDo(cmd.action, cmd.target || ""); } catch { r = {ok: false, say: "The JARVIS bridge stopped answering."}; PC.conn = false; drawModes(); }
    status(listening ? "LISTENING..." : "READY");
    remember("event", `PC ${cmd.action} ${cmd.target || ""}: ${r.say}`);
    V6.lastSay = r.say; say(r.say); speak(r.say, "en-IN");
    return true;
  }

  const _h = handle;
  handle = async function (text, tapAt = 0) {
    const plain = String(text || "").toLowerCase().replace(/[.,!?।]+/g, "").replace(/^(hey |hi |ok )?jarvis[, ]*/, "").trim();
    const a = autoCmd(plain);
    if (a !== null) {
      you(text);
      if (tapAt) { const m = "Modes change only by my owner's voice. Say it to me: “Hey JARVIS, automation mode on”."; say(m); speak(m, "en-IN"); return; }
      if (a && V6.guest) { const m = "Turn guest mode off first. Only my owner can switch on computer control."; say(m); speak(m, "en-IN"); return; }
      PC.on = a; store.set("jarvis.pcauto", a);
      let m;
      if (!a) m = "Automation mode off. I won't control this computer.";
      else if (await ping()) m = `Automation mode on. I'm connected to ${PC.name || "this computer"}. Tell me what to do, like open ${window.JARVIS_APPLE ? "Notes" : "notepad"} or volume 30.`;
      else if (window.JARVIS_APPLE) m = JARVIS_APPLE.mac ? "Automation mode on, but " + JARVIS_APPLE.noHelper : "Apple does not allow a website to control the " + JARVIS_APPLE.kind + ". I can open apps and run your shortcuts.";
      else m = "Automation mode on, but the JARVIS bridge is not running on this computer. Start “Start Website Bridge” from the pen drive or the windows folder, and allow access if the browser asks.";
      remember("event", m); drawModes(); say(m); speak(m, "en-IN"); return;
    }
    if (PC.on && !study && !busy && plain && !(window.JARVIS_APPLE && JARVIS_APPLE.kind)) { if (await tryPC(text)) return; }
    return _h.apply(this, arguments);
  };

  const _dm = drawModes;
  drawModes = function () {
    _dm();
    const el = $("modes"); if (!el || typeof PC === "undefined") return;
    const val = !PC.on ? "OFF" : PC.conn ? "ON · " + (PC.name || "PC") : "ON · NO BRIDGE";
    const cls = PC.on && !PC.conn ? "warn" : PC.on ? "on" : "";
    const hint = el.querySelector(".hint");
    const html = `<div class="m ${cls}"><i></i>PC AUTOMATION<b>${esc(val)}</b></div>`;
    if (hint) hint.insertAdjacentHTML("beforebegin", html); else el.insertAdjacentHTML("beforeend", html);
  };
  HELP.splice(4, 0, ["🖥️ AUTOMATION MODE", "“Automation mode on” (your voice only), with the JARVIS bridge running on this PC: “open notepad”, “volume 30”, “dark mode”, “organise my downloads”, “lock the computer”, “take a screenshot”, “run my hello script”, “how is my computer doing”."]);
  PC.ping = ping; PC.run = pcDo;                                  // used by apple.js on a Mac
  window.JARVIS_PC = PC;
  drawModes();
})();
