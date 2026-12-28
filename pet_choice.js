/* J.A.R.V.I.S. ROBOT PETS
   - Before JARVIS starts the first time it asks: BOY robot, GIRL robot or the classic DRAGON.
   - "PET" on the start screen, or by voice "change my pet" / "girl robot" / "boy robot" / "dragon pet".
   - The robot shows 8 expressions with their own motions, picked from what JARVIS is doing:
     sleepy (standing by), surprised (just woke), curious (listening), thinking (working),
     happy (talking), excited (a job done), angry (voice not my owner / error), confident (study mode). */
(function () {
  const KEY = "jarvis.pet";
  const css = `
#petPick{position:fixed;inset:0;z-index:500;display:none;place-items:center;background:rgba(0,4,10,.92);padding:14px}
#petPick.open{display:grid}
#petPick{overflow:auto}
#petPick .card img,#petPick .drag{max-width:170px;margin:0 auto}
#petPick .box{max-width:760px;width:100%;text-align:center;color:#cfefff;font-family:inherit}
#petPick h2{letter-spacing:.2em;color:#4fe3ff;margin:0 0 6px;font-size:clamp(18px,4vw,28px)}
#petPick p{margin:0 0 16px;opacity:.8}
#petPick .cards{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
#petPick .card{background:rgba(3,16,24,.9);border:1px solid rgba(79,227,255,.45);border-radius:12px;padding:10px;cursor:pointer;color:inherit;font:inherit;transition:transform .2s,box-shadow .2s}
#petPick .card:hover,#petPick .card:focus-visible,#petPick .card.sel{transform:translateY(-4px);box-shadow:0 0 18px rgba(79,227,255,.55);border-color:#4fe3ff;outline:0}
#petPick .card img{width:100%;aspect-ratio:1;object-fit:contain;filter:drop-shadow(0 0 6px rgba(79,227,255,.6)) drop-shadow(0 0 14px rgba(79,227,255,.25));background:radial-gradient(ellipse at 50% 92%,rgba(79,227,255,.28),rgba(79,227,255,0) 45%);animation:ppf 3s ease-in-out infinite}
#petPick .card:nth-child(2) img{animation-delay:-1s}
#petPick .card b{display:block;margin-top:6px;letter-spacing:.15em;color:#4fe3ff}
#petPick .card small{opacity:.75}
#petPick .drag{width:100%;aspect-ratio:1;display:grid;place-items:center;font-size:clamp(40px,9vw,64px);border-radius:50%;background:radial-gradient(circle,#2a0a0a,#05080d 70%)}
@keyframes ppf{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}
@media (max-width:520px){#petPick .cards{grid-template-columns:1fr 1fr}#petPick .card:last-child{grid-column:span 2}}`;
  document.head.insertAdjacentHTML("beforeend", `<style>${css}</style>`);
  document.body.insertAdjacentHTML("beforeend", `
<div id="petPick" role="dialog" aria-modal="true" aria-labelledby="ppH"><div class="box">
  <h2 id="ppH">CHOOSE YOUR J.A.R.V.I.S.</h2>
  <p>Pick the robot that will live in your dashboard. You can change it any time: say “change my pet”.</p>
  <div class="cards">
    <button class="card" data-pet="boy" type="button"><img src="pets/boy_happy.webp" alt="Boy robot"><b>BOY ROBOT</b><small>red armour, spiky hair</small></button>
    <button class="card" data-pet="girl" type="button"><img src="pets/girl_happy.webp" alt="Girl robot"><b>GIRL ROBOT</b><small>red armour, bob hair</small></button>
    <button class="card" data-pet="dragon" type="button"><div class="drag">🐉</div><b>CLASSIC</b><small>the 3D robot dragon</small></button>
  </div>
</div></div>`);
  const box = document.getElementById("petPick");
  const pet = () => { const v = localStorage.getItem(KEY); return v === "boy" || v === "girl" || v === "dragon" ? v : ""; };
  const GLB = {boy: true, girl: false};   // true = real 3D model (models3d/<who>.glb), false = picture robot
  const robotSrc = w => (GLB[w] ? "robot_glb.html" : "robot_pet.html") + "?embed=1&who=" + w;

  // put the chosen pet into the dashboard orb (and the study-board teacher)
  function apply() {
    const p = pet() || "boy";
    document.querySelectorAll("iframe").forEach(f => {
      const s = f.getAttribute("src") || "";
      if (p === "dragon") { if (/^robot(3d|_pet|_glb)\.html/.test(s)) f.setAttribute("src", f.dataset.dragon || "pet.html"); return; }
      if (/^pet\.html/.test(s)) { f.dataset.dragon = s; f.setAttribute("src", robotSrc(p)); }
      else if (/^robot(3d|_pet|_glb)\.html/.test(s) && !s.includes("who=" + p)) f.setAttribute("src", robotSrc(p));
    });
  }
  new MutationObserver(() => { if (pet() !== "dragon") apply(); }).observe(document.body, {childList: true, subtree: true});

  function choose(p) {
    localStorage.setItem(KEY, p); box.classList.remove("open"); apply();
    document.querySelectorAll("iframe").forEach(f => { try { f.contentWindow.postMessage({who: p}, "*"); } catch {} });
  }
  box.addEventListener("click", e => { const c = e.target.closest(".card"); if (c) choose(c.dataset.pet); });
  function openPick() { box.classList.add("open"); setTimeout(() => box.querySelector(".card").focus(), 50); }
  window.openPetPicker = openPick;

  // a PET button next to SETTINGS on the start screen
  const s2 = document.getElementById("setB2");
  if (s2) { s2.insertAdjacentHTML("afterend", ` <button class="btn" id="petB" type="button">PET</button>`); document.getElementById("petB").addEventListener("click", openPick); }
  if (!pet()) openPick(); else apply();

  /* ---------- what JARVIS is doing -> expression ---------- */
  let lastSay = "", lastSayAt = 0, wokeAt = 0, lastStatus = "";
  const _say = say;
  say = function (t) { lastSay = String(t || ""); lastSayAt = Date.now(); return _say.apply(this, arguments); };
  const ANGRY = /recogni[sz]e your voice|not recogni[sz]ed?|only take commands from my owner|only my owner|couldn'?t reach|error|failed|not allowed|refused|blocked/i;
  const DONE = /^(done|opening|opened|sent|saved|playing|okay,? (i'?ve|saved|done)|reminder set|alarm set|set a reminder|i'?ve (saved|set|added|opened|sent)|added|turned (on|off)|switched|great|all set)/i;
  function exprNow() {
    const now = Date.now(), st = (document.getElementById("st") || {}).textContent || "";
    const statusText = String(typeof status === "function" && window.__lastStatus || st);
    if (/LISTENING/i.test(statusText) && !/LISTENING/i.test(lastStatus)) wokeAt = now;
    lastStatus = statusText;
    const off = typeof listening !== "undefined" && !listening;      // voice link off; standing by = awake (it sits, then naps by itself)
    const talk = typeof speakingNow !== "undefined" && speakingNow;
    const recent = now - lastSayAt < 6000;
    if (typeof alarm !== "undefined" && alarm.on) return ["surprised", talk];
    if (recent && ANGRY.test(lastSay)) return ["angry", talk];
    if (typeof busy !== "undefined" && busy) return ["thinking", false];
    if (typeof study !== "undefined" && study) return [talk ? "confident" : "thinking", talk];
    if (recent && DONE.test(lastSay.trim())) return ["excited", talk];
    if (talk) return ["happy", true];
    if (off) return ["sleepy", false];
    if (now - wokeAt < 1400) return ["surprised", false];
    if (/LISTENING/i.test(statusText) && now - wokeAt < 10000) return ["curious", false];
    return ["happy", false];
  }
  // send a richer message than the old {mood}: the dragon still gets its mood, the robot gets expr
  const _petMsg = petMsg;
  petMsg = function () {
    if (pet() === "dragon") return _petMsg.apply(this, arguments);
    const [expr, talking] = exprNow();
    document.querySelectorAll("iframe").forEach(f => {
      if (/^robot(3d|_pet|_glb)\.html/.test(f.getAttribute("src") || "")) try { f.contentWindow.postMessage({embed: true, expr, talking}, "*"); } catch {}
    });
  };
  setInterval(() => { if (pet() !== "dragon") petMsg(); }, 400);   // the old timer calls the old function, so run our own
  const _status = status;
  status = function (t) { window.__lastStatus = String(t || ""); return _status.apply(this, arguments); };

  /* ---------- voice: change the pet ---------- */
  const _h = handle;
  handle = async function (text, tapAt = 0) {
    const plain = String(text || "").toLowerCase().replace(/^(hey |hi |ok )?jarvis[, ]*/, "").replace(/[.!?]+$/, "").trim();
    let p = "";
    if (/\b(girl|female|lady|woman)\b.*\b(robot|pet|avatar|look)\b|\b(robot|pet)\b.*\b(girl|female)\b/.test(plain)) p = "girl";
    else if (/\b(boy|male|man)\b.*\b(robot|pet|avatar|look)\b|\b(robot|pet)\b.*\b(boy|male)\b/.test(plain)) p = "boy";
    else if (/\b(dragon|classic)\b.*\b(pet|robot|back)?\b/.test(plain) && /\b(pet|dragon)\b/.test(plain) && /\b(change|switch|use|show|want|back|classic)\b/.test(plain)) p = "dragon";
    if (p) { you(text); choose(p); const m = p === "dragon" ? "Classic dragon is back." : `Okay, I'm your ${p} robot now.`; say(m); speak(m, "en-IN"); return; }
    if (/\b(change|switch|choose|pick|select)\b.*\b(my |the |your )?(pet|robot|avatar)\b/.test(plain)) { you(text); openPick(); say("Pick your robot: boy, girl or the classic dragon. Or just say “girl robot”."); speak("Pick your robot. Boy, girl, or the classic dragon.", "en-IN"); return; }
    return _h.apply(this, arguments);
  };
})();
