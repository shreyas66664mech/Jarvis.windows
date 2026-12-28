/* HAND MODE panel (camera preview with hand skeleton) + drop a file on the dashboard -> lesson. */
(() => {
  const css = `
#handBox{position:fixed;right:14px;top:44px;width:250px;z-index:260;display:none;border:1.5px solid var(--red,#b44dff);border-radius:8px;/* MODES_PATCH */
  background:rgba(2,12,6,.85);box-shadow:0 0 18px rgba(var(--rgb,180,77,255),.45);overflow:hidden;font:700 11px "Orbitron",sans-serif;color:#9dffc4;letter-spacing:.1em}
#handBox.on{display:block}
#handBox .h{display:flex;justify-content:space-between;padding:5px 9px;border-bottom:1px solid rgba(var(--rgb,180,77,255),.4)}
#handBox .h i{font-style:normal;color:var(--red3,#d18bff);animation:hblink 1.2s infinite}
#handBox img{display:block;width:100%;aspect-ratio:4/3;background:#020}
#handBox .g{padding:5px 9px;color:#fff;font-size:10px;min-height:14px}
@keyframes hblink{50%{opacity:.25}}
#dropZone{position:fixed;inset:0;z-index:300;display:none;align-items:center;justify-content:center;background:rgba(0,0,0,.55);
  color:#ffd84d;font:700 28px "Kalam",cursive;border:4px dashed #ffd84d}
#dropZone.on{display:flex}`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  const box = document.createElement("div"); box.id = "handBox";
  box.innerHTML = '<div class="h"><span>HAND MODE</span><i>● LIVE</i></div><img id="handImg" alt=""><div class="g" id="handG"></div>';
  document.body.appendChild(box);
  const dz = document.createElement("div"); dz.id = "dropZone"; dz.textContent = "Drop it here - I will teach it on the board";
  document.body.appendChild(dz);

  const api = () => window.pywebview && window.pywebview.api;
  let busy = false;
  setInterval(async () => {
    const a = api(); if (!a || !a.get_hand || busy) return;
    busy = true;
    try {
      const h = await a.get_hand();
      box.classList.toggle("on", !!h.on);
      if (h.on && h.img) document.getElementById("handImg").src = "data:image/jpeg;base64," + h.img;
      document.getElementById("handG").textContent = h.gesture || "";
    } catch (e) {} finally { busy = false; }
  }, 180);   /* SPEED_UP_PATCH: was 110 ms */

  /* ---- drag a file onto the dashboard ---- */
  let depth = 0;
  document.addEventListener("dragenter", e => { e.preventDefault(); depth++; dz.classList.add("on"); });
  document.addEventListener("dragleave", e => { depth = Math.max(0, depth - 1); if (!depth) dz.classList.remove("on"); });
  document.addEventListener("dragover", e => e.preventDefault());
  document.addEventListener("drop", e => {
    e.preventDefault(); depth = 0; dz.classList.remove("on");
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!f) return;
    if (f.size > 15 * 1024 * 1024) { alert("That file is too big (max 15 MB)."); return; }
    const r = new FileReader();
    r.onload = () => {
      const url = String(r.result), b64 = url.slice(url.indexOf(",") + 1);
      if ((f.type || "").startsWith("image/")) window._droppedImg = {name: f.name, url};
      const a = api(); if (a && a.drop_file) a.drop_file(f.name, f.type || "", b64);
    };
    r.readAsDataURL(f);
  });
})();

/* HAND_LESSON_PATCH: gesture guide in the MODES panel + lesson card in the hand box (display only). */
(() => {
  const G = [   /* EASY_GESTURES_PATCH */
    ["point", "☝️", "POINT", "move the mouse"], ["pinch", "🤏", "PINCH", "click / hold = drag"],
    ["open", "✋", "OPEN PALM (hold)", "show dashboard"], ["fist", "✊", "FIST (hold)", "hide dashboard"],
    ["scroll", "✌️↕️", "PEACE, move up / down", "scroll up / down"], ["peace", "✌️⏱️", "PEACE, hold still 3 s", "screenshot"]  /* PEACE_SCROLL_PATCH */, ["thumbs", "👍", "QUICK THUMB UP / DOWN", "yes / no"],
    ["thumbhold", "👍⏬", "HOLD THUMB UP / DOWN", "also scrolls"],
    ["select", "🤏➡️", "PINCH + HOLD + MOVE", "select words (pinch twice = 1 word)"],
    ["copy", "3️⃣", "3 FINGERS (hold)", "copy"], ["paste", "4️⃣", "4 FINGERS, thumb in (hold)", "paste"], ["back", "👈", "THUMB LEFT / RIGHT", "back / forward"],
    ["windows", "L", "L SIGN (hold)", "all open windows"], ["zoom", "🤏🤏", "TWO-HAND PINCH apart", "zoom"],
    ["pinky", "🤙", "LITTLE FINGER (hold)", "right-click"], ["rock", "🤘", "ROCK SIGN (hold)", "play / pause"],
    ["callme", "🤙", "CALL-ME up / down", "volume"],
  ];
  const css = `
#gGuide{margin-top:.6vh;border:1px solid rgba(180,77,255,.45);border-left:4px solid #b44dff;padding:.4vh .5vw;background:rgba(180,77,255,.05)}
#gGuide .gh{font:700 clamp(9px,.7vw,12px) var(--head,"Orbitron");letter-spacing:.12em;color:#d18bff;display:flex;justify-content:space-between}
#gGuide .gh b{color:#fff;font-weight:700}
#gGuide .gi{display:flex;gap:.5vw;align-items:center;padding:.15vh .2vw;font:600 clamp(8px,.62vw,11px) var(--body,"Rajdhani");color:#bfc6d6;border-radius:3px}
#gGuide .gi .e{width:1.9em;text-align:center;font-size:1.15em}
#gGuide .gi .n{color:#fff;font-weight:700;min-width:44%}
#gGuide .gi.ok{color:#7dffa8} #gGuide .gi.ok .n::after{content:" ✅"}
#gGuide .gi.now{background:rgba(180,77,255,.35);color:#fff;box-shadow:0 0 10px rgba(180,77,255,.7);animation:gpulse 1s infinite}
#gGuide.live{box-shadow:0 0 14px rgba(180,77,255,.45) inset}
@keyframes gpulse{50%{background:rgba(180,77,255,.12)}}
#handLesson{display:none;padding:7px 9px;border-top:1px solid rgba(180,77,255,.5);background:rgba(60,10,90,.65);color:#fff;font:600 12px "Rajdhani",sans-serif;line-height:1.3}
#handLesson.on{display:block}
#handLesson .p{font:700 10px "Orbitron",sans-serif;letter-spacing:.12em;color:#d18bff;margin-bottom:3px;display:flex;justify-content:space-between}
#handLesson .bar{height:4px;background:rgba(255,255,255,.15);margin-top:5px}#handLesson .bar i{display:block;height:100%;background:#b44dff;transition:width .3s}
#handLesson.pass{background:rgba(10,90,40,.75)}
#handLesson .hlRow{display:flex;gap:8px;align-items:center}
#hlIcon{font-size:44px;line-height:1;min-width:52px;text-align:center;animation:hlwave 1.6s ease-in-out infinite;filter:drop-shadow(0 0 8px #b44dff)}
@keyframes hlwave{0%,100%{transform:translateY(0) rotate(0)}50%{transform:translateY(-4px) rotate(-8deg)}}
#hlTip{margin-top:5px;font-size:11px;color:#e6c8ff}
#hlTip:not(:empty)::before{content:"HOW: ";font:700 9px "Orbitron",sans-serif;color:#d18bff;letter-spacing:.1em}
#hlEx{margin-top:5px;padding:5px 7px;border-left:3px solid #ffd84d;background:rgba(255,216,77,.1);font-size:11.5px;color:#fff3c4}
#hlEx:empty{display:none}
#handLesson.pass #hlEx{background:rgba(255,216,77,.22)}`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  const guide = document.createElement("div"); guide.id = "gGuide";
  guide.innerHTML = `<div class="gh"><span>✋ HAND SIGNS</span><b id="gStat">say "teach me hand gestures"</b></div>` +
    G.map(([k, e, n, d]) => `<div class="gi" data-k="${k}"><span class="e">${e}</span><span class="n">${n}</span><span>${d}</span></div>`).join("");
  const place = () => {
    const modes = document.getElementById("modes");
    if (!modes) return setTimeout(place, 300);
    const handRow = modes.querySelector('.m[data-k="hand"]');
    handRow ? handRow.after(guide) : modes.appendChild(guide);
  };
  place();
  const card = document.createElement("div"); card.id = "handLesson";
  card.innerHTML = '<div class="p"><span>HAND LESSON</span><span id="hlStep"></span></div>' +
    '<div class="hlRow"><div id="hlIcon"></div><div id="hlText"></div></div><div id="hlTip"></div><div id="hlEx"></div><div class="bar"><i id="hlBar"></i></div>';
  const box = document.getElementById("handBox"); if (box) box.appendChild(card);

  const api = () => window.pywebview && window.pywebview.api;
  let busy = false;
  setInterval(async () => {
    const a = api(); if (!a || !a.get_hand || busy) return;
    busy = true;
    try {
      const h = await a.get_hand(), L = h.lesson;
      guide.classList.toggle("live", !!h.on);
      guide.querySelectorAll(".gi").forEach(r => {
        r.classList.toggle("now", !!(L && L.key === r.dataset.k && L.state !== "pass"));
        r.classList.toggle("ok", !!(L && L.done.includes(r.dataset.k)));
      });
      document.getElementById("gStat").textContent = L ? `LESSON ${L.step}/${L.total}` : h.on ? "HAND MODE ON" : 'say "teach me hand gestures"';
      card.classList.toggle("on", !!L);
      card.classList.toggle("pass", !!(L && L.state === "pass"));
      if (L) {
        document.getElementById("hlStep").textContent = `STEP ${L.step} / ${L.total}`;
        document.getElementById("hlText").textContent = L.state === "pass" ? "✅ Passed! Good job." : L.text;
        document.getElementById("hlIcon").textContent = L.icon || "✋";
        document.getElementById("hlTip").textContent = L.state === "pass" ? "" : (L.tip || "");
        document.getElementById("hlEx").textContent = L.example ? "💡 " + L.example : "";
        document.getElementById("hlBar").style.width = (100 * L.done.length / L.total) + "%";
      }
    } catch (e) {} finally { busy = false; }
  }, 250);
})();
