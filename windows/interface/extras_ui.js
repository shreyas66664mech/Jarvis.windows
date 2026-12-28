/* HELP screen ("what can you do") + FIRST-TIME SETUP (enter your own Gemini key). */
(() => {
  const css = `
#helpBox,#keyBox{position:fixed;inset:0;z-index:400;display:none;align-items:center;justify-content:center;background:rgba(0,0,0,.6)}
#helpBox.on,#keyBox.on{display:flex}
.xcard{width:min(1100px,92vw);max-height:86vh;overflow:auto;background:rgba(6,10,14,.96);border:1.5px solid var(--red,#ff2d3d);
  border-radius:10px;box-shadow:0 0 40px rgba(var(--rgb,255,45,61),.35);padding:22px 28px;color:#dfe9f1;font:500 15px/1.45 "Rajdhani",sans-serif}
.xcard h2{margin:0 0 4px;font:700 22px "Orbitron",sans-serif;letter-spacing:.12em;color:var(--red3,#ff4b57)}
.xcard .sub{color:#8fb3c7;margin-bottom:14px}
.xgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.xsec{border:1px solid rgba(255,255,255,.1);border-radius:8px;padding:10px 14px;background:rgba(255,255,255,.02)}
.xsec h3{margin:0 0 6px;font:700 13px "Orbitron",sans-serif;letter-spacing:.14em;color:#4fe3ff}
.xsec div{margin:3px 0}.xsec b{color:#fff}
.xbtn{font:700 13px "Orbitron",sans-serif;letter-spacing:.1em;color:#000;background:var(--red3,#ff4b57);border:0;border-radius:4px;padding:10px 18px;cursor:pointer}
#keyIn{width:100%;box-sizing:border-box;margin:12px 0;padding:12px;font:600 16px monospace;background:#02070a;color:#fff;border:1px solid #4fe3ff;border-radius:6px}
#keyMsg{min-height:20px;color:#ffd84d}`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  const S = (t, rows) => `<div class="xsec"><h3>${t}</h3>${rows.map(r => `<div>${r}</div>`).join("")}</div>`;
  const help = document.createElement("div"); help.id = "helpBox";
  help.innerHTML = `<div class="xcard"><div style="display:flex;justify-content:space-between;align-items:start;gap:20px">
    <div><h2>WHAT I CAN DO</h2><div class="sub">Say <b>"Hey JARVIS"</b> and then any of these. English, Kannada and more.</div></div>
    <button class="xbtn" id="helpClose">CLOSE</button></div><div class="xgrid">
    ${S("ASK ANYTHING", ["<b>What is photosynthesis?</b>", "<b>What's 25 times 48?</b>", "<b>What time is it?</b>"])}
    ${S("MUSIC & WEB", ["<b>Play Believer</b>", "<b>Search Google for ...</b>", "<b>Open YouTube / Chrome / any app</b>"])}
    ${S("MESSAGES & CALLS", ["<b>Send Mom hi on WhatsApp</b>", "<b>Message Rahul on Instagram ...</b>", "<b>Call Mom</b>"])}
    ${S("REMINDERS & TIMERS", ["<b>Remind me in 10 minutes to drink water</b>", "<b>Set a timer for 5 minutes</b>", "<b>Remind me at 6 pm to study</b>", "<b>What are my reminders?</b> / <b>Cancel reminders</b>"])}
    ${S("MEMORY", ["<b>Remember that my exam is on Monday</b>", "<b>When is my exam?</b>", "<b>Forget everything</b>"])}
    ${S("STUDY MODE", ["<b>Study mode on</b> - then ask any question", "Drag a photo / PDF onto the screen", "<b>Stop</b> / <b>Study mode off</b>"])}
    ${S("HAND MODE", ["<b>Hand mode on</b> · <b>Teach me hand gestures</b>", "☝️ point = move mouse · 🤏 pinch = click/drag", "✌️ move up/down = scroll · hold 3 s = screenshot", "3️⃣ copy · 4️⃣ paste · 👍👎 yes / no", "✋ palm = show · ✊ fist = hide"])}
    ${S("SMART TOOLS", ["<b>What's on my screen?</b> / <b>Read this error</b>", "<b>Summarise what I copied</b>", "<b>Translate what I copied to Kannada</b>", "<b>Focus mode 25 minutes</b> / <b>Stop focus</b>", "<b>Copy</b> · <b>Paste</b> · <b>Select all</b> · <b>Undo</b> · <b>Show desktop</b>"])}  <!-- SMART_TOOLS_PATCH -->
    ${S("READ & WELLBEING", ["<b>Read this to me</b> - reads selected text or the page", "<b>Stop reading</b> / <b>Continue reading</b>", "<b>Eye care mode on / off</b> - eye breaks every 20 min, water every hour", "<b>How long have I used the laptop today?</b>"])}  <!-- MODES_PLUS_PATCH -->
    ${S("WINDOWS & SOUND", ["<b>Minimise Chrome</b> · <b>Put Chrome on the left</b>", "<b>Close everything except Chrome</b> (asks first)", "<b>Turn Chrome down</b> · <b>Set the volume to 40</b>", "<b>Undo that</b> - right after JARVIS moved or changed something"])}  <!-- POWER_PATCH -->
    ${S("RESEARCH & NEWS", ["<b>Research solar panels for 5 minutes</b>", "<b>How is the research going?</b> · <b>Open the report</b>", "<b>What is the weather?</b> · <b>My city is Mysuru</b>", "<b>Give me the news</b> · <b>News about cricket</b>"])}
    ${S("CALL MY PHONE", ["<b>Download this and call me when it's finished</b>", "<b>Research black holes for 5 minutes and call me when it's done</b>", "<b>Call me in 20 minutes</b> · <b>Test call</b>", "Answer on your phone and say what to do next", "On the phone: <b>Tell my laptop to open the report</b> · <b>Call my laptop</b>"])}  <!-- CALL_PATCH -->
    ${S("EVERY DAY", ["<b>Every weekday at 8 30 tell me the weather</b>", "<b>Every day at 9 pm remind me to study</b>", "<b>What are my routines?</b> · <b>Delete all my routines</b>", "<b>Quiet hours from 11 pm to 7 am</b> · <b>Quiet hours off</b>"])}
    ${S("COMPUTER", ["<b>Volume up / down / mute</b>", "<b>Brightness up / down</b>", "<b>Battery status</b>", "<b>Take a screenshot</b> · <b>Lock the computer</b>", "<b>Shut down / Restart</b> (asks first)"])}
    ${S("JARVIS", ["<b>Guest mode on / off</b>", "<b>Go</b> / <b>Hide</b> - hide the dashboard", "<b>Stop JARVIS</b>"])}
    </div></div>`;
  document.body.appendChild(help);
  const key = document.createElement("div"); key.id = "keyBox";
  key.innerHTML = `<div class="xcard" style="max-width:640px"><h2>WELCOME TO J.A.R.V.I.S.</h2>
    <div class="sub">First-time setup. JARVIS needs a free Google Gemini key to think.</div>
    <div>1. Open <b>aistudio.google.com/apikey</b> on any device and sign in with Google.<br>
    2. Press <b>Create API key</b> and copy it.<br>3. Paste it here. It is saved only on this pen drive.</div>
    <input id="keyIn" type="password" placeholder="AIza..." autocomplete="off" spellcheck="false">
    <div style="display:flex;gap:14px;align-items:center"><button class="xbtn" id="keySave">SAVE KEY</button><span id="keyMsg"></span></div></div>`;
  document.body.appendChild(key);

  const api = () => window.pywebview && window.pywebview.api;
  document.getElementById("helpClose").onclick = () => { help.classList.remove("on"); const a = api(); if (a && a.close_help) a.close_help(); };
  document.getElementById("keySave").onclick = async () => {
    const a = api(), v = document.getElementById("keyIn").value.trim(), m = document.getElementById("keyMsg");
    if (!a || !a.set_key) return;
    const r = await a.set_key(v);
    m.textContent = r.message || "";
    if (r.ok) { document.getElementById("keyIn").value = ""; setTimeout(() => key.classList.remove("on"), 800); }
  };
  /* ALARM_PATCH: big ringing alarm card with a STOP button */
  const ast = document.createElement("style");
  ast.textContent = `#alarmBox{position:fixed;inset:0;z-index:450;display:none;align-items:center;justify-content:center;background:rgba(0,0,0,.55)}
#alarmBox.on{display:flex}
#alarmBox .ac{text-align:center;padding:34px 50px;border:3px solid #ffd84d;border-radius:16px;background:rgba(20,14,0,.95);
  box-shadow:0 0 60px rgba(255,216,77,.5);animation:aring 1s infinite}
#alarmBox .bell{font-size:72px;display:inline-block;animation:ashake .5s infinite}
#alarmBox .at{font:700 30px "Rajdhani",sans-serif;color:#fff;margin:10px 0 6px;max-width:70vw}
#alarmBox .ah{font:600 15px "Rajdhani",sans-serif;color:#ffd84d;margin-bottom:18px}
#alarmBox button{font:700 22px "Orbitron",sans-serif;letter-spacing:.12em;padding:16px 46px;border:0;border-radius:10px;background:#ff3b3b;color:#fff;cursor:pointer}
@keyframes aring{50%{box-shadow:0 0 90px rgba(255,216,77,.85)}}
@keyframes ashake{0%,100%{transform:rotate(-14deg)}50%{transform:rotate(14deg)}}`;
  document.head.appendChild(ast);
  const alarm = document.createElement("div"); alarm.id = "alarmBox";
  alarm.innerHTML = '<div class="ac"><div class="bell">⏰</div><div class="at" id="alarmT"></div><div class="ah">Say "STOP" · press STOP · or show an open palm ✋</div><button id="alarmStop">STOP</button></div>';
  document.body.appendChild(alarm);
  document.getElementById("alarmStop").onclick = () => { const a = api(); if (a && a.stop_alarm) a.stop_alarm(); alarm.classList.remove("on"); };
  /* AUTOMATION_PATCH: first-start permission card (answer by VOICE only) */
  const perm = document.createElement("div"); perm.id = "permBox";
  perm.style.cssText = "position:fixed;inset:0;z-index:420;display:none;align-items:center;justify-content:center;background:rgba(0,0,0,.6)";
  perm.innerHTML = `<div class="xcard" style="max-width:720px"><h2>NEW COMPUTER // FULL CONTROL?</h2>
    <div class="sub">JARVIS is asking out loud. Answer with your voice: <b>"Yes"</b> or <b>"No"</b>. (Only the owner's voice counts.)</div>
    <div class="xgrid" style="grid-template-columns:1fr 1fr">
    ${S("FILES", ["Organise folders (Downloads, Desktop...)", "Undo organise", "File tasks: rename, move, zip, find"])}
    ${S("SCRIPTS", ["Run your Python / BAT / PowerShell / Bash scripts", "from the pen drive's <b>scripts</b> folder"])}
    ${S("WINDOWS SETTINGS", ["Dark / light mode", "Open Wi-Fi, Bluetooth, display, sound..."])}
    ${S("MEDIA & WORKFLOWS", ["Play / pause / next / volume", "Your own routines across apps"])}
    </div><div class="sub" style="margin-top:12px">JARVIS never deletes files and asks before anything big. Saved for this computer only.</div></div>`;
  document.body.appendChild(perm);
  window.ExtrasUI = { update(s) {
    perm.style.display = s.perm_card ? "flex" : "none";
    help.classList.toggle("on", !!s.help_open); key.classList.toggle("on", !!s.need_key);
    alarm.classList.toggle("on", !!s.alarm); if (s.alarm) document.getElementById("alarmT").textContent = s.alarm;
  } };
})();
