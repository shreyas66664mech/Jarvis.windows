/* J.A.R.V.I.S. 1.12: the small black bar at the top, the card it grows into, and the circle of light the robot jumps through.
   Drawing only: it reads nothing and sends nothing. Used twice: over all apps on a Mac (jarvis_bar.js) and inside the page on iPhone and iPad.
   const v = JarvisBar(canvas, {top}); v.set({open, mode, line, mine, say, card, pet}) */
function JarvisBar(canvas, opt) {
  "use strict";
  const g = canvas.getContext("2d"), CY = [34, 211, 238], CY2 = [125, 236, 250], GREY = [120, 150, 162], FONT = "-apple-system,'Segoe UI',system-ui,sans-serif", MONO = "ui-monospace,Menlo,Consolas,monospace";
  const now = () => performance.now() / 1000, ease = x => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); }, col = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${Math.max(0, Math.min(1, a))})`;
  const S = {open: false, mode: 0, line: "", mine: false, card: null};
  let W = 0, H = 0, full = 0, u = 1, BH = 44, top = opt.top || 8, t0 = -99, portal = false, shut = -99, active = 0, lineEnd = 0, cardEnd = 0, sayAt = 0, sayMs = 1, ck = 0, wide = 1, last = now(), shown = null, rows = [], ch = 0, born = 0, pet = null, petSrc = "", raf = 0, tick = 0;

  function size() {
    const d = window.devicePixelRatio || 1; W = canvas.clientWidth; H = canvas.clientHeight; canvas.width = Math.round(W * d); canvas.height = Math.round(H * d); g.setTransform(d, 0, 0, d, 0, 0);
    const small = W < 700; full = small ? Math.min(W - 20, 460) : Math.min(560, W * .42); u = small ? 1 : 1.12; BH = 44 * (small ? 1 : .96);
    if (shown) plan(shown);
  }
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647, bell = () => (rnd() + rnd() + rnd() - 1.5) * 1.2;
  const TH = Array.from({length: 105}, () => { const w = rnd() < .28; return [rnd() * 6.28, (w ? 28 + rnd() * 40 : 35 + rnd() * 115) / 57.3, 1 + bell() * (w ? .1 : .035), rnd() * (w ? .16 : .05), rnd() * 6.28, (280 + rnd() * 350) / 57.3, (.35 + .65 * rnd()) * (w ? .6 : 1), [[255, 140, 26], [255, 176, 52], [255, 112, 16], [255, 205, 110]][Math.floor(rnd() * 4)]]; });
  const SP = Array.from({length: 60}, () => [rnd() * 6.28, .5 + rnd() * 1.1, rnd(), .05 + rnd() * .11]);

  const box = (x, y, w, h, r) => { g.beginPath(); r = Math.min(r, w / 2, h / 2); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); };
  const line = (x, y, X, Y) => { g.beginPath(); g.moveTo(x, y); g.lineTo(X, Y); g.stroke(); };
  function cut(s, room) { if (g.measureText(s).width <= room) return s; while (s.length > 1 && g.measureText(s + "…").width > room) s = s.slice(0, -1); return s.trim() + "…"; }
  function wrap(s, font, room, most) {
    g.font = font; const out = []; let l = "";
    for (const w of String(s).split(/\s+/)) { const n = l ? l + " " + w : w; if (g.measureText(n).width <= room || !l) l = n; else { out.push(l); l = w; } }
    if (l) out.push(l);
    return (out.length > most ? [...out.slice(0, most - 1), out.slice(most - 1).join(" ")] : out).map(x => cut(x, room));
  }
  /** where every line of the card goes; its height follows the text */
  function plan(c) {
    rows = []; const x = full * .385, room = full - x - 16; let y = BH + 26 * u;
    const add = (list, font, color, lh, dx, step, dot) => list.forEach((t, i) => { rows.push({t, font, color, x: x + dx, y, step, dot: dot && !i}); y += lh; });
    const f1 = `700 ${11.5 * u}px ${FONT}`, f2 = `700 ${15 * u}px ${FONT}`, f3 = `400 ${12.5 * u}px ${FONT}`;
    add(wrap(c.kind.toUpperCase() + ":", f1, room, 1), f1, [240, 247, 250], 18 * u, 0, -1); add(wrap(c.title.toUpperCase(), f2, room, 2), f2, CY, 19 * u, 0, -1); y += 6 * u;
    c.steps.forEach((s, i) => {
      if (y > H * .6) return;
      const n = `STEP ${String(i + 1).padStart(2, "0")}: `;
      if (s[0]) { const l = wrap(n + s[0].toUpperCase() + (s[1] ? " —" : ""), f1, room - 12, 2); l.forEach((t, k) => { rows.push({t, font: f1, color: [240, 247, 250], x: x + 12, y, step: i, dot: !k, head: k ? "" : n}); y += 16 * u; }); }
      if (s[1]) add(wrap(s[1], f3, room - 12, s[0] ? 3 : 5), f3, [222, 230, 235], 17 * u, 12, i, !s[0]);
      y += 6 * u;
    });
    ch = Math.max(y + 14 * u, BH + 205 * u);
  }

  function lines(cx, cy, t, a) {
    g.lineCap = "round";
    for (let i = -1; i <= 1; i++) {
      const v = S.mode === 1 ? .55 + .4 * Math.sin(t * 9 + i * 2.1) * Math.sin(t * 2.3 + i) : S.mode === 3 ? .55 + .45 * Math.sin(t * 11 + i * 1.7) * Math.sin(t * 3.1 + i) : S.mode === 2 ? .4 + .5 * Math.max(0, Math.sin(t * 6 - i * 1.1)) : .44;
      const h = BH * .28 * Math.max(.18, Math.min(1, v)), x = cx + i * 5.4 * u;
      for (const [w, c, k] of [[8, CY, .12], [4.5, CY, .25], [2, CY2, 1]]) { g.lineWidth = w * u; g.strokeStyle = col(c, a * k); line(x, cy - h, x, cy + h); }
    }
  }
  function ring(x, y, r, c, a, solid) {
    const s = g.createRadialGradient(x, y, r * .6, x, y, r * 2.3); s.addColorStop(0, col(c, a * .45)); s.addColorStop(1, col(c, 0)); g.fillStyle = s; g.beginPath(); g.arc(x, y, r * 2.3, 0, 7); g.fill();
    g.beginPath(); g.arc(x, y, r, 0, 6.2832); g.lineWidth = 1.3 * u; if (solid) { g.fillStyle = col(c, a); g.fill(); } else { g.strokeStyle = col(c, a); g.stroke(); }
  }
  function sq(x, y, r, c, a) { g.lineWidth = 4 * u; g.strokeStyle = col(c, a * .18); box(x - r, y - r, 2 * r, 2 * r, u); g.stroke(); g.lineWidth = 1.2 * u; g.strokeStyle = col(c, a); g.stroke(); }
  const bz = (p, z) => { const v = 1 - z; return [0, 1].map(i => v * v * v * p[0][i] + 3 * v * v * z * p[1][i] + 3 * v * z * z * p[2][i] + z * z * z * p[3][i]); };
  function art(x, y, w, t, n, at, f) {
    const talk = S.mode === 3, cx = x + w / 2, cy = y + 30 * u;
    ring(cx, cy, (9 + (talk ? 1.4 * Math.sin(t * 9) : .5 * Math.sin(t * 2))) * u, CY, f, true); g.lineWidth = u; g.strokeStyle = col(CY, .8 * f); g.beginPath(); g.arc(cx, cy, 13.5 * u, 0, 7); g.stroke();
    const amp = talk ? .55 + .45 * Math.sin(t * 7) * Math.sin(t * 2.3) : .12; g.beginPath();
    for (let i = 0; i <= 110; i++) { const q = i / 110, e = Math.exp(-(((q - .32) / .12) ** 2)) + .75 * Math.exp(-(((q - .72) / .1) ** 2)); g.lineTo(x + 8 + q * (w - 14), y + 66 * u + e * 12 * u * amp * Math.sin(q * 120 + t * 14)); }
    g.lineWidth = 3 * u; g.strokeStyle = col(CY, .25 * f); g.stroke(); g.lineWidth = u; g.strokeStyle = col(CY, .95 * f); g.stroke();
    n = Math.max(1, Math.min(5, n)); const a0 = y + 100 * u, a1 = y + 186 * u, mid = (a0 + a1) / 2, xa = x + 17 * u, xb = x + w * .45, xc = x + w * .7, xd = x + w * .9;
    sq(xa, mid, 7 * u, CY, f);
    for (let i = 0; i < n; i++) {
      const yy = n === 1 ? mid : a0 + 6 * u + (a1 - a0 - 12 * u) * i / (n - 1), on = i <= at, me = i === at, A = xa + 8 * u, B = xb - 7 * u, C = xb + 7 * u, D = xc - 7 * u;
      const p1 = [[A, mid], [(A + B) / 2, mid], [(A + B) / 2, yy], [B, yy]], p2 = [[C, yy], [(C + D) / 2, yy], [(C + D) / 2, mid], [D, mid]];
      g.lineWidth = 1.1 * u; g.strokeStyle = col(on ? CY : GREY, (on ? .9 : .65) * f);
      for (const p of [p1, p2]) { g.beginPath(); g.moveTo(...p[0]); g.bezierCurveTo(...p[1], ...p[2], ...p[3]); g.stroke(); }
      ring(xb, yy, 6 * u, me ? CY2 : on ? CY : GREY, me ? f : .6 * f, me);
      if (me) { const z = (t * .9) % 1, q = z < .5 ? bz(p1, z * 2) : bz(p2, z * 2 - 1); ring(q[0], q[1], 2 * u, [255, 255, 255], f, true); }
    }
    const fin = at >= n - 1; ring(xc, mid, 6 * u, fin ? CY : GREY, .8 * f, false); g.lineWidth = 1.2 * u; g.strokeStyle = col(fin ? CY : GREY, f); line(xc + 7 * u, mid, xd - 7 * u, mid); sq(xd, mid, 6 * u, fin ? CY : GREY, f);
  }
  function inside(x0, t, f) {
    g.textAlign = "left"; g.textBaseline = "alphabetic"; g.font = `400 ${9.5 * u}px ${MONO}`; const h = "JARVIS // VISUAL EXPLAINER", on = full < 420 ? "ONLINE" : "SYS.ONLINE", cy = top + BH / 2;
    g.fillStyle = col(GREY, f); g.fillText(h, x0 + (full - g.measureText(h).width) / 2 - 4, cy + 3.5 * u);
    const ox = x0 + full - 16 - g.measureText(on).width; g.fillStyle = col(CY, f); g.fillText(on, ox, cy + 3.5 * u); g.beginPath(); g.arc(ox - 8 * u, cy, 3 * u, 0, 7); g.fill();
    const n = shown.steps.length, at = S.mode === 3 ? Math.max(0, Math.min(n - 1, Math.floor((t - sayAt) * n / Math.max(1, sayMs)))) : n - 1;
    for (const r of rows) {
      const a = f * ease((t - born - .3 - .26 * Math.max(0, r.step)) / .22); if (a <= .01) continue;
      g.font = r.font; if (r.dot) { g.fillStyle = col(CY, a); g.beginPath(); g.arc(x0 + r.x - 7 * u, top + r.y - 4 * u, 2.1 * u, 0, 7); g.fill(); }
      let x = x0 + r.x; if (r.head && r.t.startsWith(r.head)) { g.fillStyle = col(CY, a); g.fillText(r.head, x, top + r.y); x += g.measureText(r.head).width; g.fillStyle = col(r.color, a); g.fillText(r.t.slice(r.head.length), x, top + r.y); }
      else { g.fillStyle = col(r.color, a); g.fillText(r.t, x, top + r.y); }
    }
    g.font = `400 ${8.5 * u}px ${MONO}`; g.fillStyle = col([112, 128, 138], f); g.fillText(`JARVIS v1.12 // ${n > 1 ? `STEP ${at + 1} OF ${n} // ` : ""}${S.mode === 3 ? "SPEAKING" : "READY"}`, x0 + full * .385, top + ch - 11 * u);
    art(x0 + 6, top + BH + 2, full * .36, t, n, at, f);
  }

  /* ---------- the circle of light and the flying lines ---------- */
  const spot = () => { const R = W < 700 ? 78 : 110; return [R, Math.max(R * 1.25, W - R * 1.5), Math.max(R * 1.3 + 120, H - R * 1.7)]; };
  function circle(t, grow, pk) {
    const [R, ox, oy] = spot(), r = R * Math.max(.02, grow);
    let s = g.createRadialGradient(ox, oy, 0, ox, oy, r); s.addColorStop(0, "#05060a"); s.addColorStop(.93, "#05060a"); s.addColorStop(1, "rgba(5,6,10,0)"); g.fillStyle = s; g.beginPath(); g.arc(ox, oy, r, 0, 7); g.fill();
    s = g.createRadialGradient(ox, oy, r * .84, ox, oy, r * 1.35); s.addColorStop(0, "rgba(255,140,26,0)"); s.addColorStop(.33, `rgba(255,140,26,${.35 * grow})`); s.addColorStop(.6, `rgba(255,112,16,${.12 * grow})`); s.addColorStop(1, "rgba(255,112,16,0)"); g.fillStyle = s; g.beginPath(); g.arc(ox, oy, r * 1.35, 0, 7); g.fill();
    if (pk > .03) {
      if (pet && pet.width) { const h = R * 1.15 * pk, w = h * pet.width / pet.height; g.drawImage(pet, ox - w / 2, oy - h / 2, w, h); }
      else { const q = R * .36 * pk; s = g.createRadialGradient(ox - q * .3, oy - q * .4, 0, ox, oy, q); s.addColorStop(0, "#1d3a50"); s.addColorStop(1, "#04070c"); g.fillStyle = s; g.beginPath(); g.arc(ox, oy, q, 0, 7); g.fill(); g.lineWidth = 2; g.strokeStyle = col(CY, .9); g.stroke(); }
    }
    g.globalCompositeOperation = "lighter"; g.lineCap = "round";
    for (const a of TH) {
      const rr = r * a[2], len = a[1] * Math.min(1, .25 + grow), b = a[0] + t * a[5];
      g.lineWidth = .9; g.strokeStyle = col(a[7], .45 * a[6]); g.beginPath(); g.ellipse(ox, oy, rr * (1 + a[3]), rr * (1 - a[3]), a[4], b, b + len); g.stroke();
      g.lineWidth = 1.4; g.strokeStyle = col(a[7], a[6]); g.beginPath(); g.ellipse(ox, oy, rr * (1 + a[3]), rr * (1 - a[3]), a[4], b + len * .6, b + len); g.stroke();
    }
    g.lineWidth = 1.1;
    for (const a of SP) { const k = (a[2] + t * a[1]) % 1, n = a[0] + t * 5, q = r * (1 + k * .45), p = r * (1 + k * .5); g.strokeStyle = col([255, 190, 90], 1 - k); line(ox + q * Math.cos(n), oy + q * Math.sin(n), ox + p * Math.cos(n + a[3]), oy + p * Math.sin(n + a[3])); }
    g.globalCompositeOperation = "source-over";
  }
  function comet(at, back) {
    const [, ox, oy] = spot(), gx = W / 2, gy = top + BH / 2, m = ease((back ? 1 - at : at) * 1.5 - .2), c = [255, 160, 50].map((v, i) => v + (CY[i] - v) * m), bend = (ox - gx) * .25;
    g.globalCompositeOperation = "lighter"; g.lineCap = "round";
    for (let i = -1; i <= 1; i++) {
      const d = i * 5.4 * u, sw = i * 30 * Math.sin(Math.PI * at), P = [[ox + d, oy], [ox + d + bend * .3 + sw, oy * .45 + gy * .55], [gx + d + bend + sw, gy + (oy - gy) * .1], [gx + d, gy]]; let o = null;
      for (let j = 0; j <= 26; j++) { const n = bz(P, Math.max(0, Math.min(1, at + (back ? .3 : -.3) * (1 - j / 26)))), a = (j / 26) ** 2; if (o) { g.lineWidth = 9; g.strokeStyle = col(c, .15 * a); line(...o, ...n); g.lineWidth = 2.2; g.strokeStyle = col(c, a); line(...o, ...n); } o = n; }
      g.fillStyle = "#ebffff"; g.beginPath(); g.arc(...o, 2.3, 0, 7); g.fill();
    }
    g.globalCompositeOperation = "source-over";
  }

  function draw(t) {
    g.clearRect(0, 0, W, H);
    const dt = Math.min(.1, t - last); last = t; const e = t - t0, b = t - shut; let k = 0, move = false;
    if (S.open) {
      if (portal && e < 1.45) { move = true; if (e < 1.05) circle(e + 1, ease(e / .45) * (1 - ease((e - .8) / .25)), 1 - ease((e - .4) / .4)); if (e >= .85 && e < 1.4) comet(ease((e - .85) / .5), false); }
      k = ease((e - (portal ? 1.35 : 0)) / .33);
    } else {
      k = 1 - ease(b / .3);
      if (portal && b > .23 && b < 1.9) { move = true; const q = b - .23; if (q < .48) comet(1 - ease(q / .45), true); const z = q - .28; if (z > 0 && q < 1.6) circle(z + 1, ease(z / .3) * (1 - ease((q - 1.35) / .25)), ease((q - .6) / .35) * (1 - ease((q - 1.45) / .15))); }
    }
    if (k <= 0) return move || S.open || b < 2;
    if (S.card && S.mode !== 3 && t > cardEnd) S.card = null;
    const busy = S.mode || S.card || t < lineEnd || t - active < 20;
    wide = Math.max(0, Math.min(1, wide + (busy ? dt / .25 : -dt / .35)));
    if (S.card && S.card !== shown) { shown = S.card; born = t; plan(shown); }
    ck = Math.max(0, Math.min(1, ck + (S.card && k >= 1 && wide >= 1 ? dt / .38 : -dt / .3)));
    const pill = 58 * u, ek = ease(ck), w = Math.max(BH, (pill + (full - pill) * ease(wide)) * k), hh = BH + (shown ? (ch - BH) * ek : 0), x0 = W / 2 - w / 2, r = 15 * u;
    g.fillStyle = "#08090c"; box(x0, top, w, hh, r); g.fill(); g.lineWidth = 1; g.strokeStyle = ek > 0 ? "#1a3a44" : "#181e24"; g.stroke();
    if (ek > .1) { g.strokeStyle = "#26424c"; box(x0, top, w, BH, r); g.stroke(); }
    lines(k < .35 || w < BH * 1.6 ? W / 2 : x0 + BH * .56, top + BH / 2, t, 1);
    if (ek <= 0 && wide >= 1 && k >= 1 && t < lineEnd && S.line) {
      g.font = `400 ${14 * u}px ${FONT}`; g.textAlign = "center"; g.textBaseline = "alphabetic"; g.fillStyle = S.mine ? "#96a3ac" : "#e2f0f5"; const room = full - BH * 2.1; g.fillText(cut(S.line, room), x0 + BH * 1.1 + room / 2, top + BH / 2 + 5 * u); g.textAlign = "left";
    }
    const f = Math.max(0, ek * 2.2 - 1.2); if (f > 0 && shown) { g.save(); g.beginPath(); g.rect(x0, top, w, hh); g.clip(); inside(x0, t, f); g.restore(); }
    return move || k < 1 || S.mode || ck > 0 || wide > 0 || b < 2;
  }
  function loop() { raf = 0; clearTimeout(tick); if (draw(now())) raf = requestAnimationFrame(loop); else if (S.open) tick = setTimeout(kick, 1000); }
  function kick() { if (!raf) raf = requestAnimationFrame(loop); }

  function set(n) {
    const t = now();
    if (n.pet && n.pet !== petSrc) { petSrc = n.pet; const i = new Image(); i.onload = () => { pet = i; kick(); }; i.src = n.pet; }
    if (n.mode !== undefined) { if (n.mode && n.mode !== S.mode) active = t; S.mode = n.mode; }
    if (n.line !== undefined) { S.line = n.line; S.mine = !!n.mine; lineEnd = t + (n.keep || 60); active = t; }
    if (n.say) { S.card = null; sayAt = t; sayMs = n.secs || 3; }
    if (n.said) { lineEnd = t + 2; cardEnd = t + (S.card ? Math.max(5, Math.min(20, S.card.steps.join(" ").split(" ").length * .16)) : 0); active = t; }
    if (n.card !== undefined) { S.card = n.card; if (n.card && S.mode !== 3) cardEnd = t + 8; }
    if (n.open !== undefined && n.open !== S.open) {
      S.open = n.open; portal = n.portal !== false; active = t;
      if (S.open) { size(); t0 = t; S.card = null; ck = 0; wide = 1; if (n.line === undefined) S.line = ""; } else { shut = t; S.card = null; }
    }
    kick();
  }
  addEventListener("resize", () => { size(); kick(); }); size();
  return {set, state: S, info: () => ({W, H, full, ch, ck, wide, top, pet: !!pet}), at: t => draw(t), clock: now};
}
