/* J.A.R.V.I.S. VOICE ENGINE (phone)
   Runs on the phone itself with onnxruntime-web, the same models as the Windows JARVIS:
   - "Hey JARVIS" wake word (openWakeWord: melspectrogram + embedding + hey_jarvis)
   - voice activity detection (Silero VAD) to know when you stop talking
   - owner voice check (3D-Speaker CAM++ speaker embedding, Kaldi fbank features)
   The microphone audio never leaves the phone except the command itself, which goes to Gemini. */
window.VoiceEngine = (() => {
  const ORT = "https://cdn.jsdelivr.net/npm/onnxruntime-web@1.20.1/dist/";
  const MODELS = new URL("models/", document.baseURI).href;
  const SR = 16000;
  let ort = null, S = {}, ready = false, spkReady = null, stream = null, ctx = null, proc = null, srcNode = null;
  let cb = {};                       // onWake, onUtterance, onLevel, follow() -> bool
  let paused = false, running = false;
  // BARGE_IN: JARVIS learns how loud its own voice is in the mic; a louder voice for ~0.25 s stops it
  let bHist = [], bSm = [], bRun = 0, bQuiet = 0;
  const pct = (a, p) => { const b = a.slice().sort((x, y) => x - y); return b[Math.min(b.length - 1, Math.floor(b.length * p))]; };
  const stats = {stage: "idle", file: "", mb: 0, level: 0, vad: 0, wake: 0, wakePeak: 0, wakes: 0, barges: 0, utter: 0, err: ""};   // VOICE_CHECK_PATCH

  /* ---------------- loading ---------------- */
  function loadScript(src) {
    return new Promise((res, rej) => { const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = () => rej(new Error("load " + src)); document.head.appendChild(s); });
  }
  async function getBytes(name, parts) {
    const urls = (parts || [name]).map(p => MODELS + p);
    let cache = null; try { cache = await caches.open("jarvis-models-v1"); } catch {}
    const bufs = [];
    for (const u of urls) {
      let r = cache ? await cache.match(u) : null;
      stats.file = u.split("/").pop();
      if (!r) { stats.stage = "downloading"; r = await fetch(u); if (!r.ok) throw new Error("model " + u + " " + r.status); if (cache) try { await cache.put(u, r.clone()); } catch {} }
      bufs.push(new Uint8Array(await r.arrayBuffer())); stats.mb += bufs[bufs.length - 1].length / 1e6;
    }
    if (bufs.length === 1) return bufs[0];
    const all = new Uint8Array(bufs.reduce((n, b) => n + b.length, 0)); let o = 0;
    for (const b of bufs) { all.set(b, o); o += b.length; }
    return all;
  }
  const session = async (name, parts) => ort.InferenceSession.create(await getBytes(name, parts), {executionProviders: ["wasm"], graphOptimizationLevel: "all"});
  async function init() {
    if (ready) return true;
    stats.stage = "loading";
    await loadScript(ORT + "ort.min.js");
    ort = window.ort; ort.env.wasm.numThreads = 1; ort.env.wasm.wasmPaths = ORT;
    S.mel = await session("melspectrogram.onnx");
    S.emb = await session("embedding_model.onnx");
    S.ww = await session("hey_jarvis_v0.1.onnx");
    S.vad = await session("silero_vad.onnx");
    ready = true; stats.stage = "models ready";
    spkReady = session("campplus_en.onnx", ["campplus_en.onnx.part1", "campplus_en.onnx.part2", "campplus_en.onnx.part3", "campplus_en.onnx.part4"]).then(s => (S.spk = s, true)).catch(e => (console.error(e), false));
    return true;
  }

  /* ---------------- wake word (exact port of openWakeWord streaming) ---------------- */
  let raw = new Float32Array(0), melbuf = [], feats = [], warm = 0;
  function resetWake() { raw = new Float32Array(0); melbuf = Array.from({length: 76}, () => new Float32Array(32).fill(1)); feats = []; warm = 0; }
  resetWake();
  async function wakeScore(block1280) {                 // block of int16-scaled floats
    const n = new Float32Array(Math.min(raw.length + 1280, 1760));
    const keep = n.length - 1280; n.set(raw.subarray(raw.length - keep), 0); n.set(block1280, keep); raw = n;
    if (raw.length < 1760) return 0;
    const m = await S.mel.run({input: new ort.Tensor("float32", raw, [1, 1760])});
    const spec = m.output.data, frames = spec.length / 32;
    for (let f = 0; f < frames; f++) { const row = new Float32Array(32); for (let k = 0; k < 32; k++) row[k] = spec[f * 32 + k] / 10 + 2; melbuf.push(row); }
    if (melbuf.length > 97) melbuf = melbuf.slice(-97);
    const win = new Float32Array(76 * 32); melbuf.slice(-76).forEach((r, i) => win.set(r, i * 32));
    const e = await S.emb.run({input_1: new ort.Tensor("float32", win, [1, 76, 32, 1])});
    feats.push(new Float32Array(Object.values(e)[0].data)); if (feats.length > 16) feats.shift();
    if (feats.length < 16 || ++warm < 6) return 0;
    const x = new Float32Array(16 * 96); feats.forEach((r, i) => x.set(r, i * 96));
    const w = await S.ww.run({"x.1": new ort.Tensor("float32", x, [1, 16, 96])});
    return Object.values(w)[0].data[0];
  }

  /* ---------------- Silero VAD ---------------- */
  let vh = null, vc = null;
  function resetVad() { vh = new ort.Tensor("float32", new Float32Array(128), [2, 1, 64]); vc = new ort.Tensor("float32", new Float32Array(128), [2, 1, 64]); }
  async function vadProb(win512) {                      // floats in -1..1
    if (!vh) resetVad();
    const r = await S.vad.run({input: new ort.Tensor("float32", win512, [1, 512]), sr: new ort.Tensor("int64", BigInt64Array.from([16000n]), []), h: vh, c: vc});
    vh = r.hn; vc = r.cn; return r.output.data[0];
  }

  /* ---------------- owner voice: Kaldi fbank + CAM++ ---------------- */
  const WIN = new Float64Array(400).map((_, n) => Math.pow(0.5 - 0.5 * Math.cos(2 * Math.PI * n / 399), 0.85));
  const BANKS = (() => {
    const mel = f => 1127 * Math.log(1 + f / 700), lo = mel(20), hi = mel(7600), d = (hi - lo) / 81, B = [];
    for (let m = 0; m < 80; m++) {
      const l = lo + m * d, c = l + d, r = c + d, row = new Float64Array(257);
      for (let k = 0; k < 256; k++) { const f = mel(31.25 * k); if (f > l && f < r) row[k] = f <= c ? (f - l) / (c - l) : (r - f) / (r - c); }
      B.push(row);
    }
    return B;
  })();
  function fft512(re, im) {                             // in-place radix-2
    const n = 512;
    for (let i = 1, j = 0; i < n; i++) { let b = n >> 1; for (; j & b; b >>= 1) j ^= b; j ^= b; if (i < j) { [re[i], re[j]] = [re[j], re[i]]; [im[i], im[j]] = [im[j], im[i]]; } }
    for (let len = 2; len <= n; len <<= 1) {
      const a = -2 * Math.PI / len, wr = Math.cos(a), wi = Math.sin(a);
      for (let i = 0; i < n; i += len) {
        let cr = 1, ci = 0;
        for (let k = 0; k < len / 2; k++) {
          const ur = re[i + k], ui = im[i + k], xr = re[i + k + len / 2] * cr - im[i + k + len / 2] * ci, xi = re[i + k + len / 2] * ci + im[i + k + len / 2] * cr;
          re[i + k] = ur + xr; im[i + k] = ui + xi; re[i + k + len / 2] = ur - xr; im[i + k + len / 2] = ui - xi;
          const t = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = t;
        }
      }
    }
  }
  function fbank(x) {
    const n = Math.max(0, 1 + Math.floor((x.length - 400) / 160)), out = new Float32Array(n * 80);
    const re = new Float64Array(512), im = new Float64Array(512);
    for (let i = 0; i < n; i++) {
      re.fill(0); im.fill(0);
      let mean = 0; for (let k = 0; k < 400; k++) mean += x[i * 160 + k]; mean /= 400;
      for (let k = 0; k < 400; k++) re[k] = x[i * 160 + k] - mean;
      for (let k = 399; k > 0; k--) re[k] -= 0.97 * re[k - 1];
      re[0] -= 0.97 * re[0];
      for (let k = 0; k < 400; k++) re[k] *= WIN[k];
      fft512(re, im);
      for (let m = 0; m < 80; m++) {
        let e = 0; const row = BANKS[m];
        for (let k = 0; k < 257; k++) if (row[k]) e += row[k] * (re[k] * re[k] + im[k] * im[k]);
        out[i * 80 + m] = Math.log(Math.max(e, 1.1920929e-7));
      }
    }
    for (let m = 0; m < 80; m++) { let s = 0; for (let i = 0; i < n; i++) s += out[i * 80 + m]; s /= n || 1; for (let i = 0; i < n; i++) out[i * 80 + m] -= s; }
    return [out, n];
  }
  async function embed(audio) {                          // floats -1..1 @16 kHz
    if (!(await spkReady)) throw new Error("speaker model not loaded");
    const [f, n] = fbank(audio);
    if (n < 20) throw new Error("too short");
    const r = await S.spk.run({x: new ort.Tensor("float32", f, [1, n, 80])});
    const v = Float32Array.from(Object.values(r)[0].data); let s = 0; for (const a of v) s += a * a; s = Math.sqrt(s) || 1;
    return v.map(a => a / s);
  }
  const cosine = (a, b) => { let s = 0, na = 0, nb = 0; for (let i = 0; i < a.length; i++) { s += a[i] * b[i]; na += a[i] * a[i]; nb += b[i] * b[i]; } return s / (Math.sqrt(na * nb) || 1); };

  /* ---------------- microphone + the listening state machine ---------------- */
  const PRE = SR * 2;                                    // keep 2 s before the wake word
  let ring = new Float32Array(PRE), ringPos = 0, pend = new Float32Array(0), busyQ = false;
  let clock = 0, mode = "listen", rec = [], recStart = 0, lastVoice = 0, voiced = 0, voicedAfterWake = 0, recWake = false, onceResolve = null, lastWake = -9999;
  function ringPush(x) { for (let i = 0; i < x.length; i++) { ring[ringPos] = x[i]; ringPos = (ringPos + 1) % PRE; } }
  function ringTail(len) { const out = new Float32Array(len); for (let i = 0; i < len; i++) out[i] = ring[(ringPos - len + i + PRE * 2) % PRE]; return out; }
  function startRecord(wake, preSec) {
    mode = "record"; recWake = wake; rec = [ringTail(Math.floor(SR * preSec))]; recStart = clock; lastVoice = recStart; voiced = 0; voicedAfterWake = 0;
  }
  function finish() {
    stats.utter++;
    mode = "listen";
    const len = rec.reduce((n, a) => n + a.length, 0), audio = new Float32Array(len); let o = 0;
    for (const a of rec) { audio.set(a, o); o += a.length; }
    rec = []; resetVad(); resetWake();          // old "Hey JARVIS" audio must not fire again
    const info = {wake: recWake, wakeOnly: recWake && voicedAfterWake < 400, speechMs: voiced};
    if (onceResolve) { const r = onceResolve; onceResolve = null; r(audio); return; }
    if (info.wake || voiced > 300) cb.onUtterance && cb.onUtterance(audio, info);
  }
  async function step(x) {                               // x: 2048-ish floats -1..1
    const all = new Float32Array(pend.length + x.length); all.set(pend); all.set(x, pend.length);
    let off = 0;
    while (all.length - off >= 1280) {
      const blk = all.subarray(off, off + 1280); off += 1280;
      ringPush(blk);
      clock += 80; const now = clock;          // audio time in ms (works even if processing lags)
      // voice activity, in 512-sample windows (2.5 per block, the leftover is fine)
      let p = 0;
      for (let k = 0; k + 512 <= 1280; k += 512) p = Math.max(p, await vadProb(blk.slice(k, k + 512)));
      cb.onLevel && cb.onLevel(p);
      { let e = 0; for (let k = 0; k < 1280; k++) e += blk[k] * blk[k]; stats.level = Math.sqrt(e / 1280); stats.vad = p; }
      if (paused) { if (mode === "record" && !onceResolve) { mode = "listen"; rec = []; } continue; }
      if (mode === "record") {
        rec.push(blk.slice());
        if (p > 0.5) { lastVoice = now; voiced += 80; if (recWake && now - recStart > 250) voicedAfterWake += 80; }
        const dur = now - recStart, silentFor = now - lastVoice;
        // after "Hey JARVIS" alone, wait up to 1.8 s for the command before answering "Yes?"
        const quiet = recWake && voicedAfterWake < 400 ? 1800 : 700;   // FINAL_PATCH: answer sooner (was 850 ms)
        if ((voiced > 0 && silentFor > quiet && dur > 900) || dur > 10000 || (!voiced && dur > (onceResolve ? 6000 : 2500))) finish();
        continue;
      }
      // BARGE_IN: while JARVIS is talking, you start talking -> JARVIS stops and listens
      if (cb.speaking && cb.speaking() && cb.onBarge) {
        bSm.push(stats.level); if (bSm.length > 3) bSm.shift();
        const v = bSm.reduce((a, b) => a + b, 0) / bSm.length;
        // BARGE_OWNER_PATCH: stricter trigger, then stop ONLY if the owner-voice check says it is you
        if (bHist.length >= 20 && now >= bQuiet) {
          const ref = pct(bHist.slice(-150), 0.95);
          if (v > ref * 1.6 && v > 0.006 && p > 0.6) bRun++; else { bRun = 0; bHist.push(v); }
        } else bHist.push(v);
        if (bHist.length > 300) bHist = bHist.slice(-150);
        if (bRun >= 4 && now - lastWake > 1500) {
          let who = null;
          try { who = cb.bargeOwner ? await cb.bargeOwner(ringTail(Math.floor(SR * 1.2))) : null; } catch { who = false; }
          if (who === null) who = bRun >= 7;                 // no voice lock: need a longer voice
          if (who) {
            bRun = 0; bSm = []; lastWake = now; stats.barges++;
            cb.onBarge(); startRecord(false, 0.9); continue;
          }
          if (who === false) { bHist.push(v); bRun = 0; bQuiet = now + 500; stats.bargeIgnored = (stats.bargeIgnored || 0) + 1; }
        }
      } else { bSm = []; bRun = 0; bHist = []; }   // forget the last answer's loudness
      // listening: wake word, or plain speech while JARVIS waits for a follow-up
      const i16 = new Float32Array(1280); for (let k = 0; k < 1280; k++) i16[k] = Math.max(-32768, Math.min(32767, blk[k] * 32768));
      const score = await wakeScore(i16);
      stats.wake = score; stats.wakePeak = Math.max(stats.wakePeak * 0.985, score);
      if (score > (cb.speaking && cb.speaking() ? 0.8 : 0.5) && now - lastWake > 2000) { lastWake = now; stats.wakes++; cb.onWake && cb.onWake(); startRecord(true, 1.7); continue; }
      if (p > 0.6 && (onceResolve || (cb.follow && cb.follow()))) startRecord(false, 0.35);
    }
    pend = all.slice(off);
  }
    async function start(callbacks) {
    cb = callbacks || cb;
    if (running) return true;
    if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)({sampleRate: SR});
    try { ctx.resume(); } catch {}
    await init();
    try { stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false, autoGainControl: true, channelCount: 1}}); }
    catch (e) { stats.err = "Microphone blocked or missing: " + (e.name || e.message || e); stats.stage = "mic error"; throw e; }
    srcNode = ctx.createMediaStreamSource(stream);
    proc = ctx.createScriptProcessor(2048, 1, 1);
    const q = [];
    proc.onaudioprocess = e => {
      q.push(new Float32Array(e.inputBuffer.getChannelData(0)));
      if (busyQ) return;
      busyQ = true;
      (async () => { try { while (q.length) await step(q.shift()); } catch (err) { console.error(err); } busyQ = false; })();
    };
    srcNode.connect(proc); proc.connect(ctx.destination);
    resetVad(); resetWake(); running = true; stats.stage = "listening"; stats.err = "";
    return true;
  }
  function stop() {
    running = false;
    try { proc && proc.disconnect(); srcNode && srcNode.disconnect(); } catch {}
    try { stream && stream.getTracks().forEach(t => t.stop()); } catch {}
    try { ctx && ctx.close(); } catch {}
    stream = ctx = proc = srcNode = null; mode = "listen"; rec = [];
  }
  function pause(p) { paused = p; if (p) resetWake(); }
  function listenNow() { if (running && mode === "listen") startRecord(false, 0.2); }   // gesture / "Yes?" : take the next sentence
  function recordOnce(ms = 8000) {
    return new Promise(res => {
      onceResolve = res;
      setTimeout(() => { if (onceResolve === res && mode !== "record") { onceResolve = null; res(new Float32Array(0)); } }, ms);
    });
  }
  async function feed(x) { for (let i = 0; i < x.length; i += 2048) await step(x.subarray(i, i + 2048)); }   // tests: push audio without a mic
  function resume() { try { ctx && ctx.state === "suspended" && ctx.resume(); } catch {} }

  /* ---------------- helpers for the core ---------------- */
  function toWavB64(audio) {
    const n = audio.length, buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
    const w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
    w(0, "RIFF"); v.setUint32(4, 36 + n * 2, true); w(8, "WAVE"); w(12, "fmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
    v.setUint32(24, SR, true); v.setUint32(28, SR * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, n * 2, true);
    for (let i = 0; i < n; i++) v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, audio[i])) * 32767, true);
    const bytes = new Uint8Array(buf); let s = ""; for (let i = 0; i < bytes.length; i += 32768) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 32768));
    return btoa(s);
  }
  return {init, start, stop, pause, resume, listenNow, recordOnce, embed, cosine, toWavB64, fbank,
    stats, get audioState() { return ctx ? ctx.state : "none"; }, get mode() { return mode; },
    get ready() { return ready; }, get running() { return running; }, speakerReady: () => spkReady,
    _test: {feed, setCb: c => (cb = c), wakeScore, resetWake, vadProb, resetVad, get ort() { return ort; }}};
})();
