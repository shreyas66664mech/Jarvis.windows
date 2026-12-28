/* The real page in WebKit (Safari's engine) as iPhone, iPad and Mac, and in Chrome on this Mac with the real helper. */
const {webkit, chromium, devices} = require("playwright"), fs = require("fs"), path = require("path"), {spawn} = require("child_process"), os = require("os");
const ROOT = path.resolve(__dirname, ".."), SITE = "https://shreyas66664mech.github.io/Jarvis.windows/";
const TYPE = {".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg", ".glb": "model/gltf-binary", ".onnx": "application/octet-stream"};
const serve = async r => { let f = decodeURIComponent(new URL(r.request().url()).pathname.replace("/Jarvis.windows/", "")) || "index.html"; const p = path.join(ROOT, f);
  return fs.existsSync(p) && fs.statSync(p).isFile() ? r.fulfill({body: fs.readFileSync(p), contentType: TYPE[path.extname(p)] || "application/octet-stream"}) : r.fulfill({status: 404, body: ""}); };
let bad = 0, noGL = 0;      // some test Macs have no 3D graphics: the 3D robot cannot draw there
async function page(browser, name, opt) {
  const c = await browser.newContext({...opt, serviceWorkers: "block"}), p = await c.newPage(), errs = [];
  p.on("pageerror", e => { if (!/\bgl\b|WebGL|^null$/i.test(e.message)) errs.push(e.message); else noGL++; }); await c.route(SITE + "**", serve); await p.goto(SITE); await p.waitForTimeout(2500);
  return {c, p, errs, name};
}
(async () => {
  const w = await webkit.launch();
  for (const [name, opt] of [["iPhone SE", devices["iPhone SE"]], ["iPhone 15", devices["iPhone 15"]], ["iPad", {...devices["iPad (gen 7)"]}], ["Mac Safari", devices["Desktop Safari"]]]) {
    const {c, p, errs} = await page(w, name, opt);
    const tip = await p.evaluate(() => document.querySelector("#start").innerText.includes("Home Screen"));
    await p.evaluate(() => { document.querySelector("#start").style.display = "none"; });
    const more = [];
    try { const q = await p.evaluate(fs.readFileSync(path.join(__dirname, "bar_page_test.js"), "utf8")); console.log("  the bar:", q[2]); more.push(...q.slice(3)); } catch (e) { more.push("crash bar " + e.message); }
    try { const q = await p.evaluate(fs.readFileSync(path.join(__dirname, "names_page_test.js"), "utf8")); console.log("  names:", q[1], q[2]); more.push(...q.slice(3)); } catch (e) { more.push("crash names " + e.message); }
    let r; try { r = await p.evaluate(fs.readFileSync(path.join(__dirname, "apple_page_test.js"), "utf8")); } catch (e) { r = ["crash " + e.message, "", "PROBLEMS 1"]; }
    r.push(...more);
    const wrong = r.filter(x => /^(BAD|crash)/.test(x)); bad += wrong.length + errs.length;
    console.log(name, r[0], r[1], r[2], "home tip:", tip, "page errors:", errs.length, "\n  " + [...wrong, ...errs].join("\n  "));
    const e = await p.evaluate(async () => { try { await VoiceEngine.init(); await VoiceEngine._test.feed(new Float32Array(16000)); return "voice engine ready"; } catch (x) { return "voice engine: " + (x.message || x); } });
    console.log("  " + e); await c.close();
  }
  await w.close();
  /* Chrome + the real helper, already allowed on this test Mac */
  const d = path.join(os.homedir(), "Library/Application Support/JARVIS"); fs.mkdirSync(d, {recursive: true}); fs.writeFileSync(path.join(d, "permission.json"), "true");
  const h = spawn("/usr/bin/python3", [path.join(ROOT, "mac/jarvis_mac.py")], {stdio: "inherit"}); await new Promise(r => setTimeout(r, 2000));
  try {
    const b = await chromium.launch({channel: "chrome"}), {c, p} = await page(b, "Chrome", {viewport: {width: 1280, height: 800}});
    try { await c.grantPermissions(["local-network-access"], {origin: "https://shreyas66664mech.github.io"}); } catch (e) { console.log("  (permission name not known here)"); }
    const r = await p.evaluate(async () => {
      let next = {action: "mac", target: "system", message: "health"}; gemini = async () => JSON.stringify(next); speak = async () => {}; document.querySelector("#start").style.display = "none";
      await handle("automation mode on"); const a = $("msg").textContent; await handle("how is my mac"); const s = $("msg").textContent; next = {action: "mac", target: "app", message: "calculator"}; await handle("open calculator"); return [JARVIS_APPLE.kind, a, s, $("msg").textContent]; });
    await p.evaluate(async () => { ENGINE_CB.onWake(); await new Promise(r => setTimeout(r, 1500)); }); const st = JSON.parse(fs.readFileSync(path.join(d, "bar.json"), "utf8")), bar = st.open && await p.evaluate(() => JARVIS_APPLE.bar.far) && /jarvis_bar\.js/.test(require("child_process").execSync("ps ax -o command").toString()); await p.evaluate(() => sleep(true)); bad += !bar; console.log(bar ? "ok  " : "BAD ", "Hey Jarvis in Chrome opens the bar on the Mac");
    const ok = r[0] === "Mac" && /connected to/.test(r[1]) && /gigabytes free/.test(r[2]) && /Opening Calculator/.test(r[3]); bad += !ok; console.log(ok ? "ok  " : "BAD ", "Chrome with the real helper:", JSON.stringify(r)); await b.close();
  } catch (e) { bad++; console.log("BAD  Chrome:", e.message.slice(0, 300)); } finally { h.kill(); }
  if (noGL) console.log("no 3D graphics on this test Mac:", noGL, "messages"); console.log("PROBLEMS:", bad); process.exit(bad ? 1 : 0);
})();
