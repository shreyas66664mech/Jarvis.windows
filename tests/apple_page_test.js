(async () => {
  const out = [], went = [], pcs = []; let bad = 0;
  const ck = (n, g, w) => { const ok = typeof w === "function" ? w(g) : JSON.stringify(g) === JSON.stringify(w); if (!ok) bad++; out.push((ok ? "ok  " : "BAD ") + n + (ok ? "" : " -> " + JSON.stringify(g))); };
  const A = window.JARVIS_APPLE; let next = {}; let prompt = "";
  gemini = async p => { prompt = p; return JSON.stringify(typeof next === "function" ? next(p) : next); }; speak = async () => {}; A.go = h => { went.push(h); };
  contacts = [{name: "Test Person", phone: "9000000001"}]; voiceOn = false;
  const run = async (o, text = "x") => { next = o; went.length = 0; busy = false; await handle(text); return {say: $("msg").textContent, btn: [...$("act").querySelectorAll("a")].map(a => a.getAttribute("href")), went: [...went]}; };
  ck("kind", A.kind, k => ["iPhone", "iPad", "Mac"].includes(k)); ck("title", document.title, "J.A.R.V.I.S.");
  let r; const said = async (t, tap = 0) => { went.length = 0; await handle(t, tap); return {say: $("msg").textContent, went: [...went], btn: [...$("act").querySelectorAll("a")].map(a => a.getAttribute("href")), yn: $("act").querySelectorAll(".yes,.no").length}; };
  const T = A._test, W = {action: "whatsapp", target: "Test Person", message: "I'm late & sorry", reply: "Ready."}, P = JARVIS_PC;
  const WA = A.ios ? "whatsapp://send?phone=919000000001&text=I'm%20late%20%26%20sorry" : "https://wa.me/919000000001?text=I'm%20late%20%26%20sorry";
  /* yes or no */
  r = await run(W); ck("asks first", [r.went, r.btn, /Should I send .I'm late & sorry. to Test Person on WhatsApp/.test(r.say), $("act").querySelectorAll(".yes,.no").length], [[], [], true, 2]);
  ck("listens for the answer", ENGINE_CB.follow() || pendingSend.until > Date.now(), true);
  r = await said("yes"); ck("yes opens it", [r.btn, T.ask, r.yn], [[WA], null, 0]); if (A.ios) ck("yes goes to WhatsApp", r.went, [WA]);
  await run(W); r = await said("No."); ck("no sends nothing", [r.went, r.btn, r.say, T.ask], [[], [], "Okay, I did not send it.", null]);
  await run(W); next = {a: "yes"}; r = await said("sounds perfect to me"); ck("yes by meaning", r.btn, [WA]);
  await run(W); next = {a: "change", message: "ten minutes"}; r = await said("yes but tell ten minutes"); ck("change asks again", [r.btn, /ten minutes/.test(r.say), r.yn, T.ask.o.message], [[], true, 2, "ten minutes"]); r = await said("no"); ck("then no", [r.btn, T.ask], [[], null]);
  await run(W); next = {a: "unclear"}; r = await said("hmm maybe"); ck("unclear sends nothing", [r.went, r.btn, !!T.ask], [[], [], true]);
  gemini = async () => { throw {message: "offline"}; }; r = await said("well"); ck("AI away: nothing sent", [r.went, r.btn, !!T.ask], [[], [], true]); gemini = async p => { prompt = p; return JSON.stringify(typeof next === "function" ? next(p) : next); };
  next = p => /^JARVIS asked its owner/.test(p) ? {a: "other"} : {action: "answer", reply: "Seven."}; r = await said("who wrote Hamlet"); ck("other question drops it", [r.say, T.ask, r.btn], ["Seven.", null, []]);
  r = await said("yes"); ck("late yes sends nothing", [r.went, r.btn], [[], []]);
  await run(W); T.ask.until = 1; next = {action: "answer", reply: "Hm?"}; r = await said("yes"); ck("too late sends nothing", [r.went, r.btn, r.say], [[], [], "Hm?"]);
  await run(W); V6.guest = true; r = await said("yes"); ck("guest cannot say yes", [r.went, r.btn, /Only my owner/.test(r.say)], [[], [], true]); r = await run(W); ck("guest cannot start one", [T.ask, /Only my owner/.test(r.say)], [null, true]); V6.guest = false;
  await run(W); $("act").querySelector(".no").click(); await wait(50); ck("NO button", [T.ask, $("msg").textContent], [null, "Okay, I did not send it."]);
  r = await run({...W, target: "Nobody"}); ck("unknown person", [T.ask, /CONTACTS/.test(r.say)], [null, true]); r = await run({...W, message: ""}); ck("empty message", [T.ask, /What should I write/.test(r.say)], [null, true]);
  r = await run({action: "mail", target: "a@example.com", message: "hello"}); r = await said("ok"); ck("email", r.btn, ["mailto:a@example.com?body=hello"]); r = await run({action: "mail", target: "Test Person", message: "x"}); ck("email needs an address", T.ask, null);
  /* camera, thinking, places, steps */
  A.photo = async f => "PIC" + (f ? "F" : "B"); A.vision = async (q, b) => q + "|" + b; r = await run({action: "look", target: "what is this", message: "back"}); ck("camera", r.say, "what is this|PICB"); r = await run({action: "look", target: "how do I look", message: "front"}); ck("front camera", r.say, "how do I look|PICF");
  let first = true; next = () => first ? (first = false, {action: "deep", target: "write code"}) : {spoken: "Done, see the card.", full: "print(1)\n<b>x</b>"}; went.length = 0; busy = false; await handle("write code"); ck("deep card", [$("msg").textContent, $("deepText").textContent, $("deepCard").classList.contains("on")], ["Done, see the card.", "print(1)\n<b>x</b>", true]); $("deepClose").click();
  const geo = (la, lo) => Object.defineProperty(navigator, "geolocation", {configurable: true, value: {getCurrentPosition: ok => ok({coords: {latitude: la, longitude: lo}})}}); geo(12.3, 76.6);
  r = await run({action: "save_place", target: "my bike"}); ck("save place", /Saved/.test(r.say), true); r = await run({action: "go_place", target: ""}); ck("take me there", r.btn, ["https://maps.apple.com/?daddr=12.3,76.6"]);
  V6.guest = true; r = await run({action: "go_place", target: "my bike"}); ck("places are private", [r.btn, /private/.test(r.say)], [[], true]); V6.guest = false; store.set("jarvis.places", {});
  const soon = new Date(Date.now() + 6e5).toISOString(); rems = [];
  r = await run({action: "steps", steps: [{action: "note", target: "buy milk"}, {...W}, {action: "reminder", target: "drink water", when: soon}]}); ck("steps stop to ask", [/saved the note/.test(r.say), /Should I send/.test(r.say), rems.length, r.btn], [true, true, 0, []]);
  r = await said("yes"); await wait(30); ck("steps go on after yes", [rems.map(x => x.text), T.ask], [["drink water"], null]); rems = []; store.set("jarvis.rems", []);
  r = await run({action: "reminder", target: "drink water", when: soon, reply: "Okay."}); ck("reminder warns", r.say, s => /Keep JARVIS open/.test(s)); rems = []; store.set("jarvis.rems", []);
  A.fromLink = true; P.on = true; r = await run({action: "mac", target: "system", message: "shut_down"}); ck("a link cannot control the Mac", /from a link/.test(r.say), true); A.fromLink = false; P.on = false;
  if (A.ios) {
    r = await run({action: "app", target: "Spotify", reply: "Sure"}); ck("open Spotify", [r.say.startsWith("Opening spotify"), r.btn, r.went], [true, ["spotify://"], ["spotify://"]]);
    r = await run({action: "app", target: "the App Store"}); ck("app store", r.btn, ["itms-apps://"]);
    r = await run({action: "app", target: "Banana"}); ck("unknown app explains shortcuts", r.say, s => /shortcut called Banana/.test(s));
    await run({action: "sms", target: "Test Person", message: "hi", reply: "Ready."}); r = await said("yes"); ck("sms", r.went, ["sms:+919000000001&body=hi"]);
    r = await run({action: "send_setup", target: "on"}); await run({action: "sms", target: "Test Person", message: "hi"}); r = await said("yes"); ck("own shortcut sends", decodeURIComponent(r.went[0] || ""), 'shortcuts://run-shortcut?name=JARVIS Send&input=text&text={"to":"+919000000001","text":"hi"}'); await run({action: "send_setup", target: "off"}); ck("shortcut off", store.get("jarvis.sendShortcut"), false);
    r = await run({action: "facetime", target: "Test Person", reply: "Ready."}); ck("facetime", r.went, ["facetime://+919000000001"]);
    r = await run({action: "call", target: "Test Person", reply: "Calling."}); ck("call", r.went, ["tel:+919000000001"]);
    r = await run({action: "shortcut", target: "Torch on", reply: "Running it."}); ck("shortcut", r.went, ["shortcuts://run-shortcut?name=Torch%20on"]);
    r = await run({action: "youtube", target: "music", reply: "Here."}); ck("web link stays a button", [r.went, r.btn.length, /button/.test(r.say)], [[], 1, true]);
    ck("prompt names device", prompt.includes("on their " + A.kind) && prompt.includes("- facetime:") && !prompt.includes("- mac:"), true);
    await handle("automation mode on"); ck("automation honest", $("msg").textContent, s => /Apple does not allow/.test(s));
  } else {
    r = await run({action: "app", target: "Notes"}); ck("without automation", r.say, s => /Mac helper/.test(s));
    P.on = true; P.conn = true; P.run = async (a, t) => { pcs.push(a + ":" + t); return {ok: true, say: "Opening Notes."}; };
    r = await run({action: "mac", target: "app", message: "notes"}); ck("mac app", [r.say, pcs.at(-1)], ["Opening Notes.", "app:notes"]);
    ck("prompt has mac", prompt.includes("- mac: control this Mac"), true);
    r = await run({action: "app", target: "Safari"}); ck("app becomes mac", pcs.at(-1), "app:Safari");
    P.run = async (a, t) => { pcs.push(typeof t === "string" ? a + ":" + t : [a, t]); return a === "screen" ? {ok: true, say: "", image: "SCR"} : {ok: true, say: "Mac did " + a + "."}; };
    await run({action: "sms", target: "Test Person", message: "hi"}); let n0 = pcs.length; ck("helper waits for yes", pcs.filter(x => x[0] === "send").length, 0); r = await said("yes"); ck("helper sends after yes", [pcs.at(-1), r.say, r.btn], [["send", {app: "imessage", to: "+919000000001", text: "hi", subject: "", yes: true}], "Mac did send.", []]);
    await run(W); r = await said("no"); ck("helper sends nothing after no", pcs.length, n0 + 1);
    r = await run({action: "screen", target: "what is this"}); ck("screen", r.say, "what is this|SCR"); r = await run({action: "reminder", target: "water", when: soon}); ck("Apple Reminders", [pcs.at(-1)[0], /Apple Reminders/.test(r.say), rems.length], ["reminder", true, 0]);
    r = await run({action: "youtube", target: "music", reply: "Playing."}); ck("web page through helper", [/^url:https:..www.youtube/.test(pcs.at(-1)), r.btn], [true, []]);
    r = await run({action: "steps", steps: [{action: "mac", target: "app", message: "notes"}, {action: "mac", target: "media", message: "volume:30"}]}); ck("mac steps", pcs.slice(-2), ["app:notes", "media:volume:30"]);
    V6.guest = true; const n = pcs.length; r = await run({action: "mac", target: "system", message: "shut_down"}); ck("guest refused", [/guest mode/.test(r.say), pcs.length], [true, n]); V6.guest = false;
    P.conn = false; P.ping = async () => false; r = await run({action: "mac", target: "app", message: "notes"}); ck("no helper", r.say, s => /can't reach the JARVIS Mac helper/.test(s)); P.on = false;
  }
  r = await run({action: "answer", reply: "Hello there."}); ck("plain answer", [r.say, r.btn], ["Hello there.", []]);
  const w = document.documentElement; ck("no sideways scroll", w.scrollWidth <= innerWidth + 1, true);
  store.set("jarvis.pcauto", false); JarvisInstall.open(); ck("install steps", document.querySelector("#getJBox .best").innerText, s => A.mac ? /Mac helper/.test(s) : /iPhone/.test(s)); JarvisInstall.close();
  return [A.kind, innerWidth + "x" + innerHeight, "PROBLEMS " + bad, ...out];
})()
