/* NAMES_PATCH: the gear at the top right: what JARVIS calls you, what you call JARVIS, and the code that connects your phone.
   No modes and no permissions in here: those change only by the owner's voice. The code is a picture that comes straight from
   JARVIS over the page's own bridge; it is removed from the page as soon as it is not needed. */
(() => {
  const st = document.createElement("style");
  st.textContent = `
#gear{position:absolute;right:5%;top:6.2vh;width:34px;height:34px;padding:6px;border:1.5px solid rgba(var(--rgb,255,45,61),.75);border-radius:6px;background:rgba(6,12,22,.7);
  color:var(--cy,#4fe3ff);cursor:pointer;transition:.25s;z-index:5}
#gear:hover,#gear:focus-visible{color:#fff;box-shadow:0 0 14px rgba(var(--rgb,255,45,61),.6);transform:rotate(30deg);outline:none}
#gear svg{width:100%;height:100%;display:block}
#setBox{position:fixed;inset:0;z-index:390;display:none;align-items:center;justify-content:center;background:rgba(0,0,0,.6)}
#setBox.on{display:flex}
#setBox .xcard{width:min(560px,92vw)}
#setBox label{display:block;margin:12px 0 4px;font:700 12px "Orbitron",sans-serif;letter-spacing:.1em;color:#4fe3ff}
#setBox input{width:100%;box-sizing:border-box;padding:10px 12px;font:600 17px "Rajdhani",sans-serif;background:#02070a;color:#fff;border:1px solid rgba(79,227,255,.6);border-radius:6px}
#setBox input:focus{outline:none;box-shadow:0 0 10px rgba(79,227,255,.4)}
#setBox .line{display:flex;gap:14px;align-items:center;margin-top:14px}
#setBox .msg{color:#ffd84d;min-height:20px;flex:1}
#setBox .cut{border-top:1px solid rgba(255,255,255,.12);margin:18px 0 14px}
#setBox .xbtn:disabled{opacity:.5;cursor:default}
#setBox.scan #setNames{display:none}
#setQr{display:none;text-align:center;margin-top:12px}
#setBox h2{margin-bottom:14px}
#setQr img{width:min(300px,42vh);border-radius:8px;background:#fff}
#setQr div{color:#8fb3c7;margin-top:6px}`;
  document.head.appendChild(st);
  const api = () => window.pywebview && window.pywebview.api;
  const N = window.NAMES = {owner: "", bot: "JARVIS", title: "J.A.R.V.I.S."};
  const styled = n => /^[A-Za-z]{2,8}$/.test(n) ? n.toUpperCase().split("").join(".") + "." : n.toUpperCase();

  /* the fixed words of the page follow the name; what is said (chat) is left alone */
  const first = new WeakMap(), LEAVE = "#msg,#you,#setBox,script,style,.dpU,.dpJ";
  function rename() {
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let t; (t = w.nextNode());) {
      if (!first.has(t)) { if (!/J\.A\.R\.V\.I\.S\.|JARVIS/.test(t.data) || t.parentElement.closest(LEAVE)) continue; first.set(t, t.data); }
      const now = first.get(t).replace(/J\.A\.R\.V\.I\.S\./g, () => N.title).replace(/\bJARVIS\b/g, () => /“HEY JARVIS/.test(first.get(t)) ? N.bot.toUpperCase() : N.bot);
      if (t.data !== now) t.data = now;
    }
    const inp = document.getElementById("typed"); if (inp) inp.placeholder = `Type a command for ${N.title} and press Enter...`;
    document.title = N.title + " // SR-OS";
  }

  const gear = document.createElement("button"); gear.id = "gear"; gear.title = "Settings"; gear.setAttribute("aria-label", "Settings");
  gear.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.7 1.7 0 0 0-2.88 1.2V21a2 2 0 1 1-4 0v-.09a1.7 1.7 0 0 0-2.9-1.2l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 3.1 14H3a2 2 0 1 1 0-4h.09a1.7 1.7 0 0 0 1.2-2.9l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 10 3.1V3a2 2 0 1 1 4 0v.09a1.7 1.7 0 0 0 2.9 1.2l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.7 1.7 0 0 0 20.9 10H21a2 2 0 1 1 0 4h-.09a1.7 1.7 0 0 0-1.51 1z"/></svg>';
  (document.getElementById("hr") || document.body).appendChild(gear);
  const box = document.createElement("div"); box.id = "setBox";
  box.innerHTML = `<div class="xcard" role="dialog" aria-label="Settings"><div style="display:flex;justify-content:space-between;align-items:start;gap:20px"><h2>SETTINGS</h2><button class="xbtn" id="setClose">CLOSE</button></div>
    <div id="setNames"><label for="setMe">WHAT I CALL YOU</label><input id="setMe" maxlength="20" autocomplete="off" spellcheck="false">
    <label for="setBot">WHAT YOU CALL ME</label><input id="setBot" maxlength="20" autocomplete="off" spellcheck="false">
    <div class="line"><button class="xbtn" id="setSave">SAVE</button><span class="msg" id="setMsg"></span></div>
    <div class="cut"></div></div>
    <div class="line" style="margin-top:0"><button class="xbtn" id="setPhone">CONNECT PHONE</button><span class="msg" id="setPMsg"></span></div>
    <div id="setQr"><img id="setImg" alt="Code to scan with the phone"><div id="setLeft"></div></div></div>`;
  document.body.appendChild(box);
  const $ = i => document.getElementById(i);
  let turn = 0, shown = false, asking = false, told = "", mine = false;

  function open() { $("setMe").value = N.owner; $("setBot").value = N.bot; $("setMsg").textContent = ""; $("setPMsg").textContent = ""; box.classList.add("on"); }
  function drop() { shown = false; box.classList.remove("scan"); $("setImg").removeAttribute("src"); $("setQr").style.display = "none"; }
  function close() { box.classList.remove("on"); if (shown) { drop(); const a = api(); if (a) a.connect_hide(); } }
  gear.onclick = open; $("setClose").onclick = close;
  box.onclick = e => { if (e.target === box) close(); };
  document.addEventListener("keydown", e => { if (e.key === "Escape" && box.classList.contains("on")) close(); });
  $("setSave").onclick = async () => {
    const a = api(); if (!a) return;
    $("setSave").disabled = true;
    try { const r = await a.set_names($("setMe").value, $("setBot").value); $("setMsg").textContent = r.message || ""; }
    catch (e) { $("setMsg").textContent = "That did not work. Please try again."; }
    $("setSave").disabled = false;
  };
  $("setBot").onkeydown = $("setMe").onkeydown = e => { if (e.key === "Enter") $("setSave").click(); };
  $("setPhone").onclick = async () => {
    const a = api(); if (!a) return;
    $("setPMsg").textContent = "One moment...";
    try { const r = await a.connect_show(); $("setPMsg").textContent = r.message || ""; } catch (e) { $("setPMsg").textContent = "That did not work."; }
  };

  window.SettingsUI = {async update(s) {
    if (s.names && (s.names.owner !== N.owner || s.names.assistant !== N.bot)) { N.owner = s.names.owner; N.bot = s.names.assistant; N.title = styled(N.bot); mine = false; }
    if (!mine) { mine = true; rename(); setTimeout(rename, 1500); const u = $("userTag"); if (u) u.textContent = N.owner.toUpperCase(); }
    for (const id of ["pet", "holo"]) { try { $(id).contentWindow.postMessage({bot: N.bot}, "*"); } catch (e) {} }
    const c = s.connect || {left: 0, phone: ""};
    if (c.left > 0 && (!shown || c.turn !== turn) && !asking) {      // a new code: a new picture
      turn = c.turn;
      asking = true;
      try { const p = await api().connect_code(); if (p) { if (!box.classList.contains("on")) open(); $("setImg").src = p; $("setQr").style.display = "block"; box.classList.add("scan"); shown = true;
        $("setPMsg").textContent = "Open JARVIS on your phone, choose CONNECT TO LAPTOP and scan this."; } } catch (e) {}
      asking = false;
    }
    if (shown) { if (c.left > 0) $("setLeft").textContent = `Works for one phone, once. Disappears in ${c.left} seconds.`; else { drop(); $("setPMsg").textContent = c.phone ? "" : "The code is gone. Press the button for a new one."; } }
    if (c.note && !shown) $("setPMsg").textContent = c.note;
    $("setPhone").title = c.owner ? "Owner: " + c.owner + ". Another phone needs the owner's Allow." : "The first phone becomes the owner";
    if (c.phone && c.phone !== told) { told = c.phone; $("setPMsg").textContent = "Connected. This phone is the owner now: " + c.phone; }
    if (!c.phone) told = "";
  }};
})();
