/* VOICE_RING_PATCH: a ring of dots around the robot that reacts to your voice (cyan) and to JARVIS (theme colour).
   Thinking = dots chase around the ring. Resting = slow breathing.
   Also PERF: caps the dashboard animations at 30 fps (15 while you type) and skips hidden canvases, so typing stays smooth. */
(() => {
  /* ---------- perf: cap animation frames ---------- */
  const rAF = window.requestAnimationFrame.bind(window);
  let typing = 0;
  document.addEventListener("keydown", () => { typing = performance.now(); }, true);
  window.requestAnimationFrame = cb => setTimeout(() => rAF(cb), performance.now() - typing < 1500 ? 50 : 17);
  if (typeof window.wave === "function") {                // the old panel canvases are hidden: don't draw them
    const w0 = window.wave;
    window.wave = function (cv, ...a) { if (!cv || !cv.offsetParent) return; return w0.call(this, cv, ...a); };
  }

  /* ---------- the voice ring ---------- */
  const orb = document.getElementById("orb");
  if (!orb) return;
  const cv = document.createElement("canvas"); cv.id = "voiceRing";
  const st = document.createElement("style");
  st.textContent = "#voiceRing{position:absolute;left:50%;top:50%;width:138%;height:138%;transform:translate(-50%,-50%);pointer-events:none;z-index:3}";
  document.head.appendChild(st); orb.appendChild(cv);
  const g = cv.getContext("2d");
  const N = 72;
  let mic = 0, speaking = false, micS = 0, spkS = 0, think = false, last = 0;
  const api = () => window.pywebview && window.pywebview.api;
  let busy = false;
  setInterval(async () => {
    const a = api(); if (!a || !a.get_level || busy) return;
    busy = true;
    try { const r = await a.get_level(); mic = +r.mic || 0; speaking = !!r.speaking; } catch (e) {} finally { busy = false; }
    try { think = /PROCESSING|THINKING|WORKING/i.test(document.getElementById("stat").textContent || ""); } catch (e) {}
  }, 70);
  const theme = () => getComputedStyle(document.documentElement).getPropertyValue("--red").trim() || "#ff2d3d";
  function draw(t) {
    requestAnimationFrame(draw);
    const W = cv.clientWidth, H = cv.clientHeight; if (!W) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    if (cv.width !== Math.round(W * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
    const s = t / 1000, dt = Math.min(.1, s - last); last = s;
    const you = speaking ? 0 : Math.min(1, Math.pow(mic, .6) * 2.2);       // your voice (JARVIS's own voice is ignored while it speaks)
    micS += (you - micS) * Math.min(1, dt * 14);
    spkS += ((speaking ? 1 : 0) - spkS) * Math.min(1, dt * 6);
    const cx = W / 2, cy = H / 2, R = Math.min(W, H) * .37;
    const col = micS > .05 ? "79,227,255" : null, tc = theme();
    for (let i = 0; i < N; i++) {
      const a = i / N * Math.PI * 2 - Math.PI / 2;
      const n = Math.sin(i * 1.7 + s * 9) * Math.sin(i * .53 - s * 5.3);        // ripple pattern
      let r = R + Math.sin(s * 1.4 + i * .2) * 1.5;                               // breathing
      r += micS * (8 + 26 * Math.abs(n));                                         // you talking: dots jump out
      r += spkS * (5 + 9 * Math.sin(i * .45 + s * 11));                           // JARVIS talking: rolling wave
      let size = 1.6 + micS * 2.4 * Math.abs(n) + spkS * 1.2;
      let alpha = .55 + micS * .65 + spkS * .45;
      if (think && micS < .05 && spkS < .05) {                                    // thinking: a comet chases round
        const d = ((i / N - (s * .6) % 1) + 1) % 1; const b = Math.max(0, 1 - d * 6);
        size += b * 2.6; alpha = .25 + b * .75; r += b * 4;
      }
      const x = cx + Math.cos(a) * r, y = cy + Math.sin(a) * r;
      g.beginPath(); g.arc(x, y, size, 0, Math.PI * 2);
      g.fillStyle = col ? `rgba(${col},${Math.min(1, alpha)})` : tc;
      g.globalAlpha = col ? 1 : Math.min(1, alpha);
      g.shadowColor = col ? "#4fe3ff" : tc; g.shadowBlur = micS > .05 || spkS > .05 ? 8 : 0;
      g.fill(); g.globalAlpha = 1;
    }
    g.shadowBlur = 0;
  }
  requestAnimationFrame(draw);
})();
