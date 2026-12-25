/* J.A.R.V.I.S. PLUS (web) — small extras that work instantly, even without internet:
   - quick answers on the device: time, date, day, coin flip, dice, simple maths, days until a date
   - easier-to-read small text and bigger buttons on phones
   - offline start (service worker: network first, the saved copy only when offline)
   Loaded last, after every other script. Display only; modes still change by voice only. */
(() => {
  /* ---------------- readable text + bigger tap targets ---------------- */
  const css = `
:root{--dim:#b4d8e4}
#modes .hint,.note,#you,.val,.sub{color:var(--dim)}
#helpBox .g span{color:#c9e6ef}
@media (max-width:760px){
  button,.btn,[role=button]{min-height:44px}
  #modes .hint{font-size:12.5px}
  .note,#helpBox .g span{font-size:15px}
}`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  /* ---------------- quick answers ---------------- */
  const NUM = {zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
    eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19,
    twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90, hundred: 100};
  const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];

  function mathOf(s) {
    // turn "12 plus 7 times 3" / "15% of 200" / "square root of 81" into a safe expression, or null
    let e = " " + s.toLowerCase() + " ";
    e = e.replace(/\b(what is|what's|whats|calculate|calc|compute|how much is|equals?|the answer of|please|jarvis|the|an?)\b/g, " ")
      .replace(/(\d+(?:\.\d+)?)\s*(?:%|percent)\s*of\s*(\d+(?:\.\d+)?)/g, "($1/100*$2)")
      .replace(/\bsquare root of\s*(\d+(?:\.\d+)?)/g, "sqrt($1)")
      .replace(/\b(\d+(?:\.\d+)?)\s*squared\b/g, "($1^2)").replace(/\b(\d+(?:\.\d+)?)\s*cubed\b/g, "($1^3)")
      .replace(/\bplus\b|\band\b/g, "+").replace(/\bminus\b|\bless\b/g, "-")
      .replace(/\b(times|multiplied by|into|x)\b/g, "*").replace(/\b(divided by|by|over)\b/g, "/")
      .replace(/\b(to\s+)?(the\s+)?power(\s+of)?\b/g, "^").replace(/[×]/g, "*").replace(/[÷]/g, "/");
    e = e.replace(/\b([a-z]+)\b/g, w => (w in NUM ? String(NUM[w]) : w === "sqrt" ? w : " ?? "));
    if (/\?\?/.test(e)) return null;
    e = e.replace(/\s+/g, "");
    if (!/\d/.test(e) || !/[-+*/^]|sqrt/.test(e) || !/^[\d.+\-*/^()sqrt]+$/.test(e)) return null;
    // tiny recursive parser: no eval
    let i = 0;
    const peek = () => e[i], num = () => { const m = /^\d+(\.\d+)?/.exec(e.slice(i)); if (!m) throw 0; i += m[0].length; return parseFloat(m[0]); };
    const atom = () => {
      if (e.startsWith("sqrt", i)) { i += 4; return Math.sqrt(atom()); }
      if (peek() === "-") { i++; return -atom(); }
      if (peek() === "(") { i++; const v = add(); if (e[i++] !== ")") throw 0; return v; }
      return num();
    };
    const pow = () => { let v = atom(); while (peek() === "^") { i++; v = Math.pow(v, atom()); } return v; };
    const mul = () => { let v = pow(); while (peek() === "*" || peek() === "/") { const o = e[i++], w = pow(); v = o === "*" ? v * w : v / w; } return v; };
    const add = () => { let v = mul(); while (peek() === "+" || peek() === "-") { const o = e[i++], w = mul(); v = o === "+" ? v + w : v - w; } return v; };
    try { const v = add(); if (i !== e.length || !isFinite(v)) return null; return Math.round(v * 1e8) / 1e8; } catch { return null; }
  }

  function dateOf(s) {
    const now = new Date(), y = now.getFullYear();
    s = s.toLowerCase().replace(/(\d+)(st|nd|rd|th)\b/g, "$1").trim();
    if (/christmas/.test(s)) return new Date(y, 11, 25);
    if (/new year/.test(s)) return new Date(y + 1, 0, 1);
    if (/diwali|deepavali/.test(s)) return null;               // changes every year: let the brain answer
    let m = s.match(/\b(\d{1,2})\s+([a-z]+)/), d, mo;
    if (m && MONTHS.some(x => x.startsWith(m[2].slice(0, 3)))) { d = +m[1]; mo = MONTHS.findIndex(x => x.startsWith(m[2].slice(0, 3))); }
    m = s.match(/\b([a-z]+)\s+(\d{1,2})\b/);
    if (mo === undefined && m && MONTHS.some(x => x.startsWith(m[1].slice(0, 3)))) { d = +m[2]; mo = MONTHS.findIndex(x => x.startsWith(m[1].slice(0, 3))); }
    if (mo === undefined) return null;
    const yr = (s.match(/\b(20\d\d)\b/) || [])[1];
    let t = new Date(yr ? +yr : y, mo, d);
    if (!yr && t < new Date(y, now.getMonth(), now.getDate())) t = new Date(y + 1, mo, d);
    return t;
  }

  function quick(plain) {
    const p = plain.replace(/^(hey |hi |ok )?jarvis[, ]*/, "").replace(/[?.!]+$/, "").trim();
    if (/^(flip|toss) (a )?coin$|^heads or tails$/.test(p)) return "It's " + (Math.random() < 0.5 ? "heads" : "tails") + "!";
    let m = p.match(/^roll (a |the |two |2 )?(dice|die)$/);
    if (m) {
      const two = /two|2/.test(m[1] || ""), a = 1 + Math.floor(Math.random() * 6), b = 1 + Math.floor(Math.random() * 6);
      return two ? `You rolled ${a} and ${b}. Total ${a + b}.` : `You rolled a ${a}.`;
    }
    if (/^(what('s| is) the )?time( is it)?( now)?$|^what time is it( now)?$/.test(p))
      return "It's " + new Date().toLocaleTimeString([], {hour: "numeric", minute: "2-digit"}) + ".";
    if (/^(what('s| is) )?(today'?s |the )?date( today)?$|^what('s| is) today'?s date$/.test(p))
      return "Today is " + new Date().toLocaleDateString([], {weekday: "long", day: "numeric", month: "long", year: "numeric"}) + ".";
    if (/^what day is (it|today)( today)?$|^which day is today$/.test(p))
      return "Today is " + new Date().toLocaleDateString([], {weekday: "long"}) + ".";
    m = p.match(/^(how many )?days? (left )?(until|till|to|before) (.+)$|^countdown to (.+)$/);
    if (m) {
      const t = dateOf(m[4] || m[5]); if (!t) return null;
      const today = new Date(); today.setHours(0, 0, 0, 0);
      const n = Math.round((t - today) / 86400000);
      const when = t.toLocaleDateString([], {weekday: "long", day: "numeric", month: "long", year: "numeric"});
      return n === 0 ? `That's today, ${when}!` : `${n} day${n === 1 ? "" : "s"} to go, until ${when}.`;
    }
    if (/\d/.test(p) || /^(what is|what's|calculate|how much is)\b/.test(p)) {
      const v = mathOf(p);
      if (v !== null) return `That's ${v.toLocaleString("en-IN", {maximumFractionDigits: 6})}.`;
    }
    return null;
  }
  window.JarvisQuick = quick;   // for testing

  const _handle = handle;
  handle = async function (text, tapAt) {
    const raw = String(text || "").trim();
    const plain = raw.toLowerCase().replace(/[,!]+/g, "").trim();
    const ans = !busy && !(typeof study !== "undefined" && study) ? quick(plain) : null;
    if (ans) {
      you(raw); sleep(false); say(ans); speak(ans, "en-IN");
      try { followUntil = Date.now() + 10000; } catch {}
      return;
    }
    return _handle(text, tapAt);
  };

  if (typeof HELP !== "undefined" && !HELP.some(h => h[0] === "⚡ QUICK ANSWERS"))
    HELP.splice(1, 0, ["⚡ QUICK ANSWERS", "Instant, even offline: “What time is it?”, “What's the date?”, “Flip a coin”, “Roll a dice”, “What is 15% of 240?”, “12 times 7”, “How many days until Christmas?”, “Days until 10 March”."]);

  /* ---------------- offline start (service worker) ---------------- */
  if ("serviceWorker" in navigator && location.protocol === "https:")
    addEventListener("load", () => navigator.serviceWorker.register("sw.js").catch(() => {}));
})();
