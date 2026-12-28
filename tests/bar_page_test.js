/* the bar inside the page and the messages to the Mac helper: nothing is really spoken or sent */
(async () => {
  const out = []; let bad = 0; const nap = ms => new Promise(r => setTimeout(r, ms));
  const ck = (n, g, w) => { const ok = typeof w === "function" ? w(g) : JSON.stringify(g) === JSON.stringify(w); if (!ok) bad++; out.push((ok ? "ok  " : "BAD ") + n + (ok ? "" : " -> " + JSON.stringify(g))); };
  const A = window.JARVIS_APPLE, B = A && A.bar; if (!B) return ["no bar", "", "PROBLEMS 1"];
  const P = JARVIS_PC, keep = {gemini, run: P.run, on: P.on, conn: P.conn, voiceOn}; let asked = 0;
  voiceOn = false; followUntil = 0; document.querySelector("#start").style.display = "none"; const pp = document.getElementById("petPick"); if (pp) pp.classList.remove("open");
  gemini = async () => { asked++; return JSON.stringify({kind: "Concept explanation", title: "Black hole", steps: [{name: "Gravity", text: "Pulls very strongly."}, {name: "Light", text: "Cannot escape."}]}); };
  const LONG = "A black hole is a place in space where gravity is so strong that nothing can escape from it, not even light.";
  const all = () => B.sent.reduce((a, o) => ({...a, ...o}), {});
  /* 1. inside the page */
  P.on = false; B.hide(); B.sent.length = 0; ck("closed at first", B.open, false);
  await speak("hello", "en-IN"); ck("closed bar shows nothing", B.sent.length, 0);
  ENGINE_CB.onWake(); await nap(80); ck("Hey Jarvis opens it", [B.open, B.far, document.getElementById("jbar").style.display, B.view.state.open], [true, false, "block", true]);
  ck("it never takes a touch", getComputedStyle(document.getElementById("jbar")).pointerEvents, "none");
  you("what is a black hole"); ck("my words", [all().line, all().mine], ["what is a black hole", true]);
  await speak("Opening YouTube.", "en-IN"); await nap(30); ck("short answer: no card", [asked, all().card], [0, undefined]);
  const s = speak(LONG, "en-IN"); await nap(60); await s; ck("long answer: card", [asked, B.view.state.card && B.view.state.card.title, B.view.state.card.steps[0]], [1, "Black hole", ["Gravity", "Pulls very strongly."]]);
  gemini = async () => { throw Error("offline"); }; speak(LONG + " " + "It forms when a big star falls into itself.", "en-IN"); await nap(80); ck("AI away: the sentences", [B.view.state.card.kind, B.view.state.card.title, B.view.state.card.steps.length], ["ANSWER", "black hole", 2]);
  study = true; asked = 0; B.sent.length = 0; speak(LONG, "en-IN"); await nap(40); ck("lesson: no card over the board", all().card, undefined); study = false;
  await handle("go"); await nap(30); ck("go closes it", [B.open, B.view.state.open], [false, false]);
  onPhrase("hey jarvis"); ck("basic listener opens it too", B.open, true); sleep(true); ck("sleep closes it", B.open, false);
  /* 2. through the Mac helper */
  if (A.mac) {
    const got = []; let works = true; P.on = P.conn = true; P.run = async (a, d) => { got.push([a, d]); return {ok: works, say: ""}; }; gemini = keep.gemini;
    ENGINE_CB.onWake(); await nap(150); ck("Mac: goes to the helper", [B.far, got[0][0], got[0][1].open, got.some(x => /^data:image\/(webp|png)/.test(x[1].pet || ""))], [true, "bar", true, true]);
    ck("Mac: small enough", Math.max(...got.map(x => JSON.stringify(x[1]).length)), n => n < 62000);
    await speak("Done.", "en-IN"); await nap(20); ck("Mac: order kept", got.map(x => x[1].said ? "said" : x[1].say ? "say" : "").filter(Boolean), ["say", "said"]);
    works = false; await speak("Hello.", "en-IN"); await nap(60); ck("helper gone: shown in the page", [B.far, B.view.state.open], [false, true]); B.hide(); await nap(20); ck("closed", B.open, false);
  }
  gemini = keep.gemini; P.run = keep.run; P.on = keep.on; P.conn = keep.conn; voiceOn = keep.voiceOn; busy = false;
  return [A.kind, innerWidth + "x" + innerHeight, "PROBLEMS " + bad, ...out];
})()
