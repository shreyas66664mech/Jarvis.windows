/* NAMES_V1: what JARVIS calls you, what you call JARVIS, and the button that connects the laptop.
   In the phone app the rules live in Names.java; in a browser (Mac, iPhone, iPad, Windows) they are here. */
(() => {
  const ask = (f, ...a) => { try { return AJ && AJ[f] ? AJ[f](...a) : null; } catch { return null; } };
  const info = () => { try { return JSON.parse(ask("names") || "null"); } catch { return null; } };
  let bot = store.get("jarvis.botName", "") || "";
  const custom = () => !!bot && bot.toLowerCase() !== "jarvis";
  const dotted = () => /^[a-z]{2,9}$/i.test(bot) ? bot.toUpperCase().split("").join(".") + "." : bot.toUpperCase();
  const out = s => !custom() ? String(s ?? "") : String(s ?? "").replace(/J\.A\.R\.V\.I\.S\./g, dotted())
    .replace(/(?<!\bfor )(?<!\bAllow )\b(JARVIS|Jarvis|jarvis)\b(?! (?:app|auto send|tile|pet)\b)/g, m => m === "JARVIS" ? bot.toUpperCase() : bot);
  /* ---------- a browser has no app to ask: the same rules in short ---------- */
  const NOT = /^(the|a|an|and|or|you|me|my|yes|no|ok|okay|hey|hi|hello|stop|open|close|go|back|play|pause|call|send|start|off|on|time|music|what|who|why|how|when|where|google|siri|alexa|computer|laptop|phone|mom|dad)$/i;
  const wrong = (n, who) => !n ? "" : !/^[\p{L}\p{M}\p{N} ]{2,20}$/u.test(n) ? `Use 2 to 20 letters for ${who}.` : who === "my name" && NOT.test(n) ? "That is an everyday word. I would wake up all the time. Please choose another name." : "";
  const flat = s => s.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]/gu, "").replace(/ph/g, "f").replace(/ck|c|q/g, "k").replace(/z/g, "s").replace(/(.)\1+/gu, "$1").replace(/[aeiouy]+/g, "a");
  function far(a, b) { const d = [...Array(b.length + 1).keys()]; for (let i = 1; i <= a.length; i++) { let p = d[0]; d[0] = i; for (let j = 1; j <= b.length; j++) { const q = d[j]; d[j] = Math.min(q + 1, d[j - 1] + 1, p + (a[i - 1] !== b[j - 1])); p = q; } } return d[b.length]; }
  /** is the owner's name for JARVIS in this sentence? {at, end} of the words; a similar sound counts only after "hey" */
  function find(t) {
    const w = [...String(t || "").matchAll(/[\p{L}\p{M}\p{N}']+/gu)], me = flat(bot), low = bot.toLowerCase().replace(/ /g, "");
    for (let i = 0; i < w.length; i++) for (let n = 3; n > 0; n--) {
      if (i + n > w.length) continue;
      const s = w.slice(i, i + n).map(x => x[0]).join(""), hey = i > 0 && /^(hey|hi|ok|okay|hello)$/i.test(w[i - 1][0]);
      if (s.toLowerCase() === low && (hey || i === 0) || hey && me.length > 2 && far(flat(s), me) <= (me.length > 5 ? 1 : 0)) return {at: hey ? w[i - 1].index : w[i].index, end: w[i + n - 1].index + w[i + n - 1][0].length};
    }
    return null;
  }
  const here = t => { const m = find(t); return m ? t.slice(0, m.at) + "Hey Jarvis" + t.slice(m.end) : t; };
  const canon = t => !custom() ? t : AJ && AJ.canon ? ask("canon", String(t || "")) || t : here(String(t || ""));
  const guest = () => typeof V6 !== "undefined" && V6.guest;
  /** "call me Tony", "from now on you are Ultron": by meaning, so any way of saying it works */
  async function takes(t) {
    if (AJ || !/\b(name|names|named|call|calls|called|address|rename|nickname|known as|you are|you're)\b|ಹೆಸರು|ಕರೆ/i.test(t) || t.length > 140) return "";
    if (/\b(whatsapp|phone|ring|dial|number|video)\b/i.test(t) || /^(please )?call (?!me\b|you)/i.test(t)) return "";
    let j; try { j = parseJSON(await gemini(`The owner speaks to a voice assistant called ${bot || "Jarvis"}. Does the sentence ask to CHANGE a name? Judge the meaning, never exact words. Reply with JSON only: {"change":"me|you|none","name":""}
me = how the assistant shall address the owner from now on. you = a new name for the assistant. none = everything else: asking what a name is, phoning or messaging somebody, "call me when ...", "call me back".
Sentence: ${JSON.stringify(t)}`, {temp: 0, timeout: 5000})); } catch { return ""; }
    const n = String(j && j.name || "").trim(); if (!n || !/^(me|you)$/.test(j.change)) return "";
    if (guest()) return "Only my owner can change names.";
    const bad = wrong(n, j.change === "you" ? "my name" : "your name"); if (bad) return bad;
    if (j.change === "me") { window.__ajNames(n, bot); return `Okay, I will call you ${n}.`; }
    window.__ajNames("", n); return `Okay, my name is ${n} now.`;
  }

  /* every text that stands on the page */
  const first = new WeakMap(), title = document.title;
  function paint(root) {
    if (!root) return;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) {
      const p = n.parentElement;
      if (!p || p.closest("script,style,[data-keep],#msg,#you,#heard,#uname")) continue;
      const was = first.get(n), src = was && n.data === was.shown ? was.src : n.data;
      if (!/jarvis|J\.A\.R\.V/i.test(src)) continue;
      const shown = out(src);
      first.set(n, {src, shown});
      if (n.data !== shown) n.data = shown;
    }
  }
  function all() {
    paint(document.body);
    document.title = out(title);
    $("typed").placeholder = out("Type a command for J.A.R.V.I.S. ...");
  }
  window.__ajNames = (owner, name) => {
    if (owner) { uname = owner; store.set("jarvis.name", owner); }
    bot = name && name.toLowerCase() !== "jarvis" ? name : "";
    store.set("jarvis.botName", bot);
    $("uname").textContent = (uname || "BOSS").toUpperCase();
    all(); ear();
  };

  /* "Hey Ultron" on a computer: the voice engine only knows "Hey Jarvis", so the browser's own speech service listens for another name.
     iPhone, iPad and Android browsers cannot listen twice at the same time: there "Hey Jarvis" wakes JARVIS. */
  const TWO = !AJ && !/Android|iPhone|iPad|iPod/i.test(navigator.userAgent) && !(navigator.maxTouchPoints > 1 && /Mac/.test(navigator.platform)) && (window.SpeechRecognition || window.webkitSpeechRecognition);
  let sr = null, srOn = false, woke = 0, slow = 400;
  const want = () => !!TWO && custom() && listening && typeof V6 !== "undefined" && V6.engine && document.visibilityState === "visible";
  function ear() {
    if (!want()) { if (sr && srOn) try { sr.abort(); } catch {} return; }
    if (srOn) return;
    if (!sr) {
      sr = new TWO(); sr.continuous = true; sr.interimResults = true; sr.lang = "en-IN";
      sr.onresult = ev => { for (let i = ev.resultIndex; i < ev.results.length; i++) nameHeard(ev.results[i][0].transcript.trim(), ev.results[i].isFinal); };
      sr.onerror = ev => { slow = /not-allowed|service/.test(ev.error) ? 60000 : ev.error === "network" ? 5000 : 400; };
      sr.onend = () => { srOn = false; setTimeout(ear, slow); };
    }
    try { sr.start(); srOn = true; slow = 400; } catch {}
  }
  function nameHeard(t, fin) {
    if (speakingNow || busy) return;
    const m = find(t); if (!m) return;
    if (!fin) { if (Date.now() - woke > 4000) { woke = Date.now(); ENGINE_CB.onWake(); } return; }
    if (Date.now() - woke > 4000) ENGINE_CB.onWake();
    woke = 0;
    onPhrase("Hey Jarvis " + (V6.owner ? "" : t.slice(m.end).trim()));       // with the voice lock on, the order is spoken again, so the voice can be checked
  }
  setInterval(ear, 3000);

  /* said and shown */
  const _say = say; say = t => _say(out(t));
  const _speak = speak; speak = (t, ...r) => _speak(out(t), ...r);
  const _draw = drawModes; drawModes = function () { _draw.apply(this, arguments); paint($("modes")); };
  const _help = showHelp; showHelp = function () { const r = _help.apply(this, arguments); paint($("helpGrid")); return r; };

  /* heard and typed */
  const _phrase = onPhrase; onPhrase = t => _phrase(canon(t));
  const _handle = handle;
  handle = async function (text, tapAt = 0) {
    text = canon(text);
    const a = AJ ? ask("takes", String(text || "")) : await takes(String(text || ""));          // "call me Tony", "your name is Ultron", "connect my laptop"
    if (a === "yes") { you(text); return; }
    if (a) { you(text); say(a); speak(a, "en-IN"); return; }
    return _handle.call(this, text, tapAt);
  };

  /* settings */
  window.jarvisNames = {
    open() {
      const i = info();
      $("sbot").value = custom() ? bot : "JARVIS"; $("serr").textContent = "";
      $("slink").textContent = !i ? "" : i.linked ? "Connected with a laptop. Scan again to use another one." : "Not connected yet.";
      $("scanB").style.display = i ? "" : "none";
      const p = $("sbot").nextElementSibling; if (!i && !TWO && p) p.textContent = "On this device “Hey Jarvis” wakes me. After that you can use the new name.";
      else if (!i && p) p.textContent = "For example Ultron: then say “Hey Ultron”. “Hey Jarvis” always works too. Another name is heard by your browser's own speech service while I listen.";
    },
    save(owner, name) {
      const r = ask("saveNames", owner, name);
      if (r) return r;
      if (r === null) {                                   // not in the app
        if (guest()) return "Only my owner can change names.";
        const bad = wrong(owner, "your name") || wrong(name, "my name"); if (bad) return bad;
        window.__ajNames(owner, name);
      }
      return "";
    }
  };
  $("scanB").addEventListener("click", () => {
    const e = ask("connectLaptop");
    if (e) $("serr").textContent = e; else $("sdlg").classList.remove("open");
  });
  const v = $("vcOpen2"); if (v) $("hush").after(v);       // the gear took the place of the old button row

  window.jarvisNames.test = {find, canon, takes, nameHeard, wrong, two: !!TWO};
  const i = info();
  if (i) window.__ajNames(i.owner, i.bot); else all();
})();
