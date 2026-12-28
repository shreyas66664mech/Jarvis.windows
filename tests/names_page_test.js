/* names, settings and the short dashboard, inside the page: nothing is really sent */
(async () => {
  const out = []; let bad = 0; const ck = (n, g, w) => { const ok = typeof w === "function" ? !!w(g) : JSON.stringify(g) === JSON.stringify(w); if (!ok) bad++; out.push((ok ? "ok  " : "BAD ") + n + (ok ? "" : " -> " + JSON.stringify(g))); };
  const T = jarvisNames.test, keep = {uname, bot: store.get("jarvis.botName", ""), gemini, handle: null, owner: V6.owner, guest: V6.guest, busy, speakingNow, voiceOn}; voiceOn = false; busy = false; speakingNow = false;
  document.querySelector("#start").style.display = "none"; { const p = document.getElementById("petPick"); if (p) p.classList.remove("open"); }
  $("setB").click(); ck("gear opens the settings", $("sdlg").classList.contains("open"), true);
  const g = $("setB").getBoundingClientRect(); ck("gear is at the top right", [g.top < 60, innerWidth - g.right < 40, g.width >= 40], [true, true, true]);
  $("sname").value = "Tony"; $("sbot").value = "stop"; $("sf").requestSubmit(); ck("everyday word refused", $("serr").textContent, t => /everyday/.test(t));
  $("sbot").value = "Ultron"; $("sf").requestSubmit(); ck("saved", [uname, store.get("jarvis.botName", ""), $("uname").textContent], ["Tony", "Ultron", "TONY"]); $("sdlg").classList.remove("open");
  ck("title shows it", document.querySelector("h1").textContent, t => /U\.L\.T\.R\.O\.N/.test(t));
  const yes = ["hey ultron open youtube", "Hey ultra on", "hey altron what time is it", "ultron open youtube", "ok Ultron"], no = ["open the ultra settings", "the altar on the hill", "hey what is on tv", "I like ultra HD", "hey jarvis open youtube"];
  ck("heard", yes.map(t => !!T.find(t)), yes.map(() => true)); ck("not heard", no.map(t => !!T.find(t)), no.map(() => false)); ck("order kept", T.canon("hey ultron open youtube"), "Hey Jarvis open youtube");
  let wakes = 0; const w = ENGINE_CB.onWake; ENGINE_CB.onWake = () => { wakes++; }; const said = []; const ph = handle; handle = async t => { said.push(t); };
  V6.owner = null; T.nameHeard("hey ultron", false); T.nameHeard("hey ultron open", false); T.nameHeard("hey ultron open youtube", true); await new Promise(r => setTimeout(r, 50)); ck("wakes once, does the order", [wakes, said], [1, ["open youtube"]]);
  V6.owner = [1]; T.nameHeard("hey ultron open youtube", true); await new Promise(r => setTimeout(r, 50)); ck("voice lock: the order is asked again", [wakes, said.length, followUntil > Date.now()], [2, 1, true]); V6.owner = keep.owner; handle = ph; ENGINE_CB.onWake = w; followUntil = 0;
  let n = 0; gemini = async () => { n++; return '{"change":"me","name":"Captain"}'; }; ck("by voice", [await T.takes("I would love it if you called me Captain"), uname], ["Okay, I will call you Captain.", "Captain"]);
  ck("phoning is no name", [await T.takes("call mom"), await T.takes("call Tony on whatsapp"), n], ["", "", 1]);
  V6.guest = true; ck("guest refused", await T.takes("call me Bob"), t => /owner/.test(t)); V6.guest = keep.guest;
  gemini = keep.gemini; window.__ajNames("", "JARVIS"); ck("back to JARVIS", document.querySelector("h1").textContent, t => /J\.A\.R\.V\.I\.S/.test(t));
  uname = keep.uname; store.set("jarvis.name", uname); $("uname").textContent = (uname || "BOSS").toUpperCase(); window.__ajNames("", keep.bot); busy = keep.busy; speakingNow = keep.speakingNow; voiceOn = keep.voiceOn;
  const last = innerWidth > 600 ? "app" : "mini", h = Math.round(document.getElementById(last).getBoundingClientRect().bottom - document.getElementById("app").getBoundingClientRect().top); if (innerWidth <= 900) ck("dashboard is short", h, v => v < (innerWidth > 600 ? 2000 : 640)); ck("no sideways scrolling", document.documentElement.scrollWidth <= innerWidth + 1, true);
  return [innerWidth + "x" + innerHeight, "height " + h, "PROBLEMS " + bad, ...out];
})()
