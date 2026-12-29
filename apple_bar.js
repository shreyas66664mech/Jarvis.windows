/* J.A.R.V.I.S. 1.13 for iPhone, iPad and Mac: "Hey Jarvis" opens the small bar at the top, not the dashboard.
   Mac: the helper shows it over all apps (when automation mode is on). iPhone and iPad: at the top of the JARVIS page, because Apple allows no layer over other apps.
   While JARVIS explains something, the bar grows into a card. "Go" closes it. */
(() => {
  const A = window.JARVIS_APPLE; if (!A || typeof JarvisBar !== "function") return;
  const P = () => window.JARVIS_PC || {}, B = A.bar = {open: false, far: false, turn: 0, sent: []}; let view = null, off = 0, petPic = "", chain = Promise.resolve();
  const cv = document.createElement("canvas"); cv.id = "jbar"; cv.setAttribute("aria-hidden", "true");
  cv.style.cssText = "position:fixed;inset:0;width:100vw;height:100vh;height:100dvh;z-index:330;pointer-events:none;display:none"; document.body.appendChild(cv);

  function near(o) {
    if (o.open) { cv.style.display = "block"; if (!view) { const s = document.createElement("div"); s.style.cssText = "position:fixed;top:0;height:env(safe-area-inset-top);visibility:hidden"; document.body.appendChild(s); view = JarvisBar(cv, {top: s.offsetHeight + 8}); s.remove(); B.view = view; } }
    if (view) view.set(o);
    if (o.open === false) setTimeout(() => { if (!B.open) cv.style.display = "none"; }, 2200);
  }
  function send(o) { B.sent.push(o); if (B.sent.length > 40) B.sent.shift(); if (!B.far) return near(o);
    chain = chain.then(() => P().run("bar", o)).then(r => { if (r && r.ok) return; if (B.open && B.far) { B.far = false; near({open: true, portal: false, ...o}); } }).catch(() => { B.far = false; }); }

  /** the chosen robot as a small picture */
  function robot() {
    if (petPic) return Promise.resolve(petPic);
    const p = localStorage.getItem("jarvis.pet") || "boy"; if (p !== "boy" && p !== "girl") return Promise.resolve("");
    return new Promise(res => { const i = new Image(); i.onload = () => { const c = document.createElement("canvas"); c.height = 170; c.width = Math.round(170 * i.width / i.height); c.getContext("2d").drawImage(i, 0, 0, c.width, c.height);
      try { petPic = c.toDataURL("image/webp", .85); for (let n = c.width; petPic.length > 60000 && n > 40;) { n = Math.round(n * .7); const m = document.createElement("canvas"); m.width = n; m.height = Math.round(n * c.height / c.width); m.getContext("2d").drawImage(c, 0, 0, m.width, m.height); petPic = m.toDataURL("image/webp", .85); } if (petPic.length > 60000) petPic = ""; } catch { petPic = ""; } res(petPic); }; i.onerror = () => res(""); i.src = "pets/" + p + "_happy.webp"; });
  }
  addEventListener("storage", e => { if (e.key === "jarvis.pet") petPic = ""; }); robot();

  function rest() { clearTimeout(off); off = setTimeout(() => { if (B.open && !speakingNow && !busy) shut(); else if (B.open) rest(); }, 180000); }
  function open() {
    rest(); if (B.open) return; B.open = true;
    B.far = !!(A.mac && P().on && P().conn && P().run);
    send({open: true, mode: 1, pet: petPic, name: store.get("jarvis.botName", "") || "JARVIS"}); robot().then(p => { if (p && B.open) send({pet: p}); });
  }
  function shut() { if (!B.open) return; clearTimeout(off); send({open: false, mode: 0}); B.open = false; B.turn++; }
  B.show = open; B.hide = shut;
  addEventListener("pagehide", () => { if (B.open && B.far) shut(); });

  const explains = t => t.split(/\s+/).length >= 14 || t.length >= 95, clip = (s, n) => String(s || "").replace(/\s+/g, " ").trim().slice(0, n);
  let asked = "";
  function plain(text) {
    const p = text.split(/(?<=[.!?।])\s+/).map(s => s.trim()).filter(Boolean);
    while (p.length > 5) { let at = 0; for (let i = 0; i + 1 < p.length; i++) if (p[i].length + p[i + 1].length < p[at].length + p[at + 1].length) at = i; p.splice(at, 2, p[at] + " " + p[at + 1]); }
    const t = asked.replace(/^(hey |ok )?(jarvis[ ,]*)?((please|can you|could you|tell me|explain|what is|what are|who is|about|the|a|an|me|to)\s+)*/i, "").replace(/[?.! ]+$/, "");
    return {kind: "ANSWER", title: clip(t.split(/\s+/).slice(0, 5).join(" "), 60) || "JARVIS", steps: p.map(s => ["", clip(s, 220)])};
  }
  async function outline(text) {
    try {
      const j = parseJSON(await gemini(`You make the picture card that is shown while JARVIS speaks. Reply with JSON only: {"kind":"","title":"","steps":[{"name":"","text":""}]}
kind = 1 or 2 words for what this is, such as CONCEPT EXPLANATION, HOW TO, NEWS, WEATHER, YOUR DAY, ANSWER. title = the topic in 1 to 4 words.
steps = 2 to 4 points in the order JARVIS says them. name = 1 to 3 words. text = at most 9 words.
Only facts from what JARVIS says; for a school or science concept you may add well-known facts. Never invent personal facts. Write in the language of what JARVIS says.
Owner asked: ${JSON.stringify(asked)}
JARVIS says: ${JSON.stringify(text)}`, {temp: .3, timeout: 4000}));
      const steps = (Array.isArray(j.steps) ? j.steps : []).slice(0, 4).map(s => [clip(s.name, 40), clip(s.text, 120)]).filter(s => s[0] || s[1]);
      return j.title && steps.length ? {kind: clip(j.kind, 24) || "ANSWER", title: clip(j.title, 60), steps} : null;
    } catch { return null; }
  }
  B.plain = plain; B.outline = outline;

  /* ---------- what JARVIS does -> the bar ---------- */
  const _wake = ENGINE_CB.onWake; ENGINE_CB.onWake = function () { open(); send({mode: 1}); return _wake.apply(this, arguments); };
  const _phrase = onPhrase; onPhrase = function (t) { if (!speakingNow && WAKE.test(t)) open(); return _phrase.apply(this, arguments); };
  const _sleep = sleep; sleep = function (on) { if (on) shut(); return _sleep.apply(this, arguments); };
  const _you = you; you = function (t) { if (t) { asked = String(t); if (B.open) { rest(); send({line: clip(t, 200), mine: true}); } } return _you.apply(this, arguments); };
  let mode = 0; const _status = status;
  status = function (t) {
    if (B.open && !speakingNow) { const m = /PROCESS|WORKING|SEARCH|BRIEF|THINK|LOOK/i.test(t) ? 2 : /HEARING/i.test(t) || /LISTENING/i.test(t) && Date.now() < followUntil ? 1 : 0; if (m !== mode) send({mode: mode = m}); }
    return _status.apply(this, arguments);
  };
  const _speak = speak;
  speak = async function (text, lang) {
    const t = clip(text, 900), my = ++B.turn; if (!B.open || !t) return _speak.apply(this, arguments);
    rest(); send({mode: mode = 3, line: t.slice(0, 200), say: true, secs: Math.max(1, Math.max(t.split(" ").length, t.length / 7) / 2.6 + .7), keep: 600});
    const lesson = typeof study !== "undefined" && study || lessonRun.on;
    if (explains(t) && !lesson) { let done = false; const put = c => { if (c && !done && my === B.turn && B.open) { done = true; send({card: c}); } }; outline(t).then(c => put(c || plain(t))); setTimeout(() => put(plain(t)), 3200); }
    try { return await _speak.apply(this, arguments); }
    finally { if (my === B.turn && B.open) send({mode: mode = Date.now() < followUntil ? 1 : 0, said: true}); }
  };
})();
