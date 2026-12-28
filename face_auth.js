/* FACE_AUTH (FINAL_PATCH): JARVIS knows its owner by FACE or VOICE.
   - "learn my face" / "remember my face" (only the owner, by voice): 5 camera pictures -> a face print
     stored ONLY on this device (localStorage). Never uploaded, never sent to Gemini.
   - "forget my face" removes it.  "check my face" / "verify me" checks now.
   - When JARVIS starts and a face print exists, the camera looks for about 2 s. Face match = owner
     (for 30 minutes), same as passing the voice check. No face enrolled, camera blocked or no match:
     the normal owner-voice check decides, nothing changes.
   Models: OpenCV Zoo YuNet (face finder, 0.2 MB) + SFace (face print, 37 MB, loaded only after you enrol). */
(() => {
  "use strict";
  const g = n => { try { return eval(n); } catch { return undefined; } };
  const KEY = "jarvis.face.v1", MATCH = 0.40, VALID_MS = 30 * 60 * 1000;
  const ORT = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.20.1/dist/";
  const DET = "models/face/face_detection_yunet_2023mar.onnx", REC = "models/face/face_recognition_sface_2021dec.onnx";
  const FA = {okUntil: 0, last: null, busy: false};
  window.FaceAuth = FA;

  const saved = () => { try { const v = JSON.parse(localStorage.getItem(KEY) || "null"); return Array.isArray(v) && v.length === 128 ? Float32Array.from(v) : null; } catch { return null; } };
  const loadScript = src => new Promise((res, rej) => { const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = () => rej(new Error("load " + src)); document.head.appendChild(s); });
  async function ortLib() {
    if (!window.ort) await loadScript(ORT + "ort.min.js");
    const o = window.ort; try { o.env.wasm.wasmPaths = ORT; o.env.wasm.numThreads = 1; } catch {}
    return o;
  }
  async function bytes(u) {
    let c = null; try { c = await caches.open("jarvis-face-v1"); } catch {}
    let r = c && await c.match(u);
    if (!r) { r = await fetch(u); if (!r.ok) throw new Error("model " + r.status); if (c) try { await c.put(u, r.clone()); } catch {} }
    return new Uint8Array(await r.arrayBuffer());
  }
  const S = {};
  async function sess(name, url) {
    if (!S[name]) { const o = await ortLib(); S[name] = await o.InferenceSession.create(await bytes(url), {executionProviders: ["wasm"], graphOptimizationLevel: "all"}); }
    return S[name];
  }

  /* ---- face finder: YuNet 640x640, BGR 0..255 ---- */
  const C640 = document.createElement("canvas"); C640.width = C640.height = 640;
  async function detect(src, w, h) {
    const o = await ortLib(), det = await sess("det", DET);
    const sc = Math.min(640 / w, 640 / h), x = C640.getContext("2d", {willReadFrequently: true});
    x.fillStyle = "#000"; x.fillRect(0, 0, 640, 640); x.drawImage(src, 0, 0, w * sc, h * sc);
    const px = x.getImageData(0, 0, 640, 640).data, P = 640 * 640, inp = new Float32Array(3 * P);
    for (let i = 0; i < P; i++) { inp[i] = px[i * 4 + 2]; inp[P + i] = px[i * 4 + 1]; inp[2 * P + i] = px[i * 4]; }
    const out = await det.run({input: new o.Tensor("float32", inp, [1, 3, 640, 640])});
    return decode(out, sc);
  }
  function decode(out, sc) {
    let best = null;
    for (const s of [8, 16, 32]) {
      const cols = 640 / s, cls = out["cls_" + s].data, obj = out["obj_" + s].data, bb = out["bbox_" + s].data, kp = out["kps_" + s].data;
      for (let i = 0; i < cls.length; i++) {
        const score = Math.sqrt(Math.min(1, Math.max(0, cls[i])) * Math.min(1, Math.max(0, obj[i])));
        if (score < 0.6 || (best && score <= best.score)) continue;
        const r = Math.floor(i / cols), c = i % cols;
        const cx = (c + bb[i * 4]) * s, cy = (r + bb[i * 4 + 1]) * s, w = Math.exp(bb[i * 4 + 2]) * s, h = Math.exp(bb[i * 4 + 3]) * s;
        const pts = []; for (let k = 0; k < 5; k++) pts.push([(kp[i * 10 + 2 * k] + c) * s / sc, (kp[i * 10 + 2 * k + 1] + r) * s / sc]);
        best = {score, box: [(cx - w / 2) / sc, (cy - h / 2) / sc, w / sc, h / sc], pts};
      }
    }
    return best;
  }

  /* ---- face print: align the 5 points to SFace's 112x112 template, RGB 0..255 ---- */
  const TPL = [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655], [70.7299, 92.2041]];
  function similarity(src) {
    const n = 5; let sx = 0, sy = 0, dx = 0, dy = 0;
    for (let i = 0; i < n; i++) { sx += src[i][0]; sy += src[i][1]; dx += TPL[i][0]; dy += TPL[i][1]; }
    sx /= n; sy /= n; dx /= n; dy /= n;
    let num1 = 0, num2 = 0, den = 0;
    for (let i = 0; i < n; i++) {
      const px = src[i][0] - sx, py = src[i][1] - sy, qx = TPL[i][0] - dx, qy = TPL[i][1] - dy;
      num1 += px * qx + py * qy; num2 += px * qy - py * qx; den += px * px + py * py;
    }
    const a = num1 / den, b = num2 / den;
    return {a, b, tx: dx - (a * sx - b * sy), ty: dy - (b * sx + a * sy)};
  }
  const C112 = document.createElement("canvas"); C112.width = C112.height = 112;
  async function embed(src, pts) {
    const o = await ortLib(), rec = await sess("rec", REC), M = similarity(pts);
    const x = C112.getContext("2d", {willReadFrequently: true});
    x.setTransform(1, 0, 0, 1, 0, 0); x.fillStyle = "#000"; x.fillRect(0, 0, 112, 112);
    x.setTransform(M.a, M.b, -M.b, M.a, M.tx, M.ty); x.drawImage(src, 0, 0); x.setTransform(1, 0, 0, 1, 0, 0);
    const px = x.getImageData(0, 0, 112, 112).data, P = 112 * 112, inp = new Float32Array(3 * P);
    for (let i = 0; i < P; i++) { inp[i] = px[i * 4]; inp[P + i] = px[i * 4 + 1]; inp[2 * P + i] = px[i * 4 + 2]; }
    const out = await rec.run({data: new o.Tensor("float32", inp, [1, 3, 112, 112])});
    const v = Float32Array.from(out.fc1.data); let n = 0; for (const t of v) n += t * t; n = Math.sqrt(n) || 1;
    return v.map(t => t / n);
  }
  const cosine = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; };

  /* ---- camera ---- */
  async function withCamera(fn, ms) {
    let stream = null;
    try {
      stream = await navigator.mediaDevices.getUserMedia({video: {facingMode: "user", width: {ideal: 640}, height: {ideal: 480}}, audio: false});
      const v = document.createElement("video"); v.muted = true; v.playsInline = true; v.srcObject = stream;
      await v.play(); const end = Date.now() + ms;
      while (!v.videoWidth && Date.now() < end) await new Promise(r => setTimeout(r, 50));
      return await fn(v, end);
    } finally { if (stream) stream.getTracks().forEach(t => t.stop()); }
  }

  /* check: look for the owner's face for up to `ms` */
  async function check(ms = 2200) {
    const ref = saved(); if (!ref || FA.busy || !navigator.mediaDevices) return null;
    FA.busy = true; const t0 = performance.now();
    try {
      await sess("det", DET); await sess("rec", REC);           // load first, so the camera time is spent looking
      return await withCamera(async (v, end) => {
        let best = -1;
        while (Date.now() < end) {
          const f = await detect(v, v.videoWidth, v.videoHeight);
          if (f) { const s = cosine(await embed(v, f.pts), ref); best = Math.max(best, s); if (s >= MATCH) break; }
          await new Promise(r => setTimeout(r, 120));
        }
        FA.last = best; if (best >= MATCH) FA.okUntil = Date.now() + VALID_MS;
        console.log(`JARVIS face check ${best.toFixed(2)} (${best >= MATCH ? "owner" : "no match"}) in ${((performance.now() - t0) / 1000).toFixed(1)}s`);
        return best >= MATCH;
      }, ms);
    } catch (e) { console.warn("face check:", e.message || e); return null; }
    finally { FA.busy = false; }
  }
  async function enrol() {
    return withCamera(async (v) => {
      const embs = []; const stop = Date.now() + 15000;
      while (embs.length < 5 && Date.now() < stop) {
        const f = await detect(v, v.videoWidth, v.videoHeight);
        if (f && f.score > 0.8) { embs.push(await embed(v, f.pts)); (g("beep") || (() => {}))(1200, 60); await new Promise(r => setTimeout(r, 350)); }
        else await new Promise(r => setTimeout(r, 150));
      }
      if (embs.length < 3) return false;
      const m = new Float32Array(128); embs.forEach(e => e.forEach((t, i) => m[i] += t));
      let n = 0; for (const t of m) n += t * t; n = Math.sqrt(n);
      localStorage.setItem(KEY, JSON.stringify(Array.from(m, t => t / n)));
      FA.okUntil = Date.now() + VALID_MS; return true;
    }, 16000);
  }
  FA.check = check; FA.enrol = enrol; FA.saved = saved; FA._t = {decode, similarity, embed, detect, cosine};

  /* ---- owner rule: face OR voice ---- */
  try {
    const _isOwner = g("isOwner");
    if (typeof _isOwner === "function") {
      isOwner = async function (audio) {
        if (FA.okUntil > Date.now() && !(g("V6") || {}).guest) return true;      // face already verified
        return _isOwner.apply(this, arguments);
      };
    }
  } catch (e) { console.warn("face: owner hook", e); }

  /* ---- voice commands ---- */
  const tell = t => { try { g("say")(t); g("speak")(t, "en-IN"); } catch {} };
  const LEARN = /^(?:(?:hey |ok |okay )?jarvis[ ,]*)?(learn|remember|register|save|scan|enrol|enroll|add)\s+(my\s+)?face$/i;
  const FORGET = /^(?:(?:hey |ok |okay )?jarvis[ ,]*)?(forget|delete|remove|clear)\s+(my\s+)?face$/i;
  const CHECK = /^(?:(?:hey |ok |okay )?jarvis[ ,]*)?(check|verify|scan)\s+(my\s+face|me|the owner|owner)$|^face (check|scan|unlock)$/i;
  const _h = g("handle");
  if (typeof _h === "function") {
    handle = async function (text) {
      const t = String(text || "").trim().replace(/[.!?]+$/, "");
      if (LEARN.test(t) || FORGET.test(t) || CHECK.test(t)) {
        try { g("you")(text); } catch {}
        const V = g("V6") || {};
        if (V.guest) { tell("Face settings are only for my owner. Guest mode is on."); return; }
        const voiceOk = !V.owner || (V.lastScoreAt && Date.now() - V.lastScoreAt < 60000 && V.lastScore >= (g("OWNER_MIN") || 0.45));
        if (LEARN.test(t) && !voiceOk) { tell("Say it with your voice, so I can check it is my owner first."); return; }
        if (FORGET.test(t)) { localStorage.removeItem(KEY); FA.okUntil = 0; tell("Done. I forgot your face. I will know you by your voice."); return; }
        if (CHECK.test(t)) {
          if (!saved()) { tell("I don't know your face yet. Say: learn my face."); return; }
          tell("Look at the camera."); const r = await check(3000);
          tell(r ? "Face verified. Welcome back, " + (g("NAME") ? g("NAME")() : "boss") + "." : r === false ? "I can't see your face clearly. Your voice still works." : "I can't use the camera right now. Your voice still works.");
          return;
        }
        tell("Look at the camera and keep your face in the light. I will take five pictures."); try { g("status")("LEARNING YOUR FACE"); } catch {}
        try {
          const ok = await enrol();
          tell(ok ? "Done. I know your face now. It stays only on this device." : "I couldn't see your face clearly. Try again in better light.");
        } catch (e) { tell("I can't use the camera here, so I will know you by your voice."); console.warn(e); }
        try { g("status")("LISTENING..."); } catch {}
        return;
      }
      return _h.apply(this, arguments);
    };
  }

  /* ---- at start: quiet face check in the background (never delays the first answer) ---- */
  let started = false;
  const tryStart = () => {
    if (started || !saved()) return;
    const V = g("V6") || {}, running = V.engine || (window.VoiceEngine && VoiceEngine.running) || g("listening");
    if (!running) return;
    started = true;
    try { g("status")("OWNER CHECK: FACE + VOICE"); } catch {}
    check(2200).then(r => {
      if (r) { try { g("say")("Face verified. Welcome back, " + (g("NAME") ? g("NAME")() : "boss") + "."); } catch {} }
      try { const s = document.getElementById("stat"); if (s && /OWNER CHECK/.test(s.textContent)) g("status")("LISTENING..."); } catch {}
    });
  };
  setInterval(tryStart, 1500);
  document.addEventListener("visibilitychange", () => { if (!document.hidden && saved() && FA.okUntil < Date.now()) { started = false; } });
})();
