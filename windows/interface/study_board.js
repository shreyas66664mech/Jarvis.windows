/* STUDY MODE blackboard for the J.A.R.V.I.S. dashboard.
   StudyBoard.update(state) is called from the dashboard's poll() with
   state.study, state.lesson, state.lesson_id, state.lesson_step, state.lesson_status. */
(() => {
  const css = `
/* STUDY_TEACHER_PATCH: the board is a window, the teacher pet stands beside it */
#studyDim{position:fixed;inset:0;z-index:199;display:none;background:rgba(0,0,0,.25)}
html.studying #studyDim{display:block}
#board{position:fixed;left:4vw;top:7vh;width:60vw;height:80vh;z-index:200;display:none;flex-direction:column;background:
  radial-gradient(ellipse at 50% 0%,rgba(255,255,255,.05),transparent 60%),#0b0d0c;color:#f4f1e8;
  border:10px solid #5a3c22;border-radius:10px;box-shadow:0 0 0 2px #2c1c10,0 18px 60px rgba(0,0,0,.8),inset 0 0 40px rgba(0,0,0,.7);
  font:500 clamp(15px,1.15vw,22px)/1.5 "Kalam","Segoe Print","Comic Sans MS",cursive}
#board.on{display:flex}
#teacher{position:fixed;left:66vw;top:20vh;width:30vw;height:66vh;z-index:201;display:none;pointer-events:none}
html.studying #teacher{display:block}
#teacher iframe{position:absolute;left:0;right:0;bottom:0;margin:auto;width:28vw;height:28vw;max-height:52vh;max-width:52vh;border:0;background:transparent}
#teacher .bubble{position:absolute;left:0;right:0;top:0;margin:auto;max-width:28vw;padding:14px 18px;border-radius:16px;
  background:#f8f6ee;color:#16130f;font:600 clamp(14px,1.05vw,19px)/1.4 "Kalam",cursive;box-shadow:0 8px 30px rgba(0,0,0,.5);
  opacity:0;transform:translateY(8px);transition:opacity .3s,transform .3s;max-height:none;overflow:visible}
#teacher .bubble.on{opacity:1;transform:none}
#teacher .bubble::after{content:"";position:absolute;left:30%;bottom:-14px;border:14px solid transparent;border-bottom:0;border-top-color:#f8f6ee}
#teacher .name{position:absolute;left:0;right:0;bottom:-4px;text-align:center;font:700 12px "Orbitron",sans-serif;letter-spacing:.2em;color:#ffd84d}
#board .sum{display:none;margin:12px 0 0;padding:14px 20px;border:2px solid #9fe8ff;border-radius:8px;background:rgba(159,232,255,.05)}
#board .sum.shown{display:block;animation:chalk .6s ease-out}
#board .sum h3{margin:0 0 6px;font:700 13px "Orbitron",sans-serif;letter-spacing:.16em;color:#9fe8ff}
#board .sum ul{margin:0;padding-left:1.2em}
#board .sum li{margin:3px 0}
#board .bhead{display:flex;align-items:center;gap:16px;padding:12px 24px;border-bottom:2px solid rgba(255,255,255,.12);
  font:700 15px "Orbitron",sans-serif;letter-spacing:.14em;color:#ffd84d}
#board .bhead .t{flex:1;color:#f4f1e8;font:700 clamp(18px,1.6vw,28px) "Kalam",cursive;letter-spacing:0}
#board .bhead button{font:700 13px "Orbitron",sans-serif;letter-spacing:.08em;color:#0b0d0c;background:#ffd84d;border:0;border-radius:4px;padding:10px 16px;cursor:pointer}
#board .q{padding:10px 28px 0;color:#9fe8ff;font-size:.85em}
#board .steps{flex:1;overflow:auto;padding:14px 28px 40px;scroll-behavior:smooth}
#board .step{display:none;margin:0 0 18px;padding:12px 18px;border-left:4px solid rgba(255,216,77,.25);border-radius:6px;transition:opacity .4s,background .4s}
#board .step.shown{display:block;animation:chalk .6s ease-out}
#board .step.now{border-left-color:#ffd84d;background:rgba(255,216,77,.06);opacity:1}
#board .step.past{opacity:.7}
#board .step .n{font:700 12px "Orbitron",sans-serif;color:#ffd84d;letter-spacing:.12em;margin-bottom:4px}
#board .row{display:flex;flex-wrap:wrap;gap:18px;align-items:flex-start}
#board .txt{flex:1 1 420px;min-width:0}
#board .fig{flex:0 1 460px;min-width:260px}
#board .fig svg{width:100%;height:auto;max-height:340px}
#board .three{width:100%;height:340px;border:1px solid rgba(255,255,255,.15);border-radius:8px;background:#050706;cursor:grab;position:relative}
#board .three .hint{position:absolute;left:8px;bottom:6px;font:600 11px "Rajdhani",sans-serif;color:#8aa}
#board .ans{display:none;margin:10px 0 0;padding:14px 18px;border:2px dashed #7dffb0;border-radius:8px;color:#d9ffe8;font-size:1.05em}
#board .ans.shown{display:block;animation:chalk .6s ease-out}
#board .think{padding:40px 28px;color:#ffd84d;font-size:1.2em}
#board .think i{display:inline-block;animation:blink 1s infinite}
#board .katex{color:#fffbe6}
@keyframes chalk{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes blink{50%{opacity:.2}}
html.studying #guestTag{display:none}`;
  const style = document.createElement("style"); style.textContent = css; document.head.appendChild(style);
  const font = document.createElement("link"); font.rel = "stylesheet";
  font.href = "https://fonts.googleapis.com/css2?family=Kalam:wght@400;700&display=swap"; document.head.appendChild(font);

  const board = document.createElement("div"); board.id = "board";
  board.innerHTML = `<div class="bhead"><span>STUDY MODE</span><span class="t" id="bTitle">Ask me any question</span>
    <button type="button" id="bClose">CLOSE BOARD</button></div><div class="q" id="bQ"></div>
    <div class="steps" id="bSteps"><div class="think">Ask any question: physics, maths, chemistry... I will teach it on this board.</div></div>`;
  document.body.appendChild(board);
  document.getElementById("bClose").style.display = "none";  /* VOICE_ONLY_MODES_PATCH: say "study mode off" */
  if (0) document.getElementById("bClose").onclick = () => {
    try { window.pywebview.api.send_command("study mode off"); } catch (e) {}
  };

  /* ---------- helpers ---------- */
  function clean(html) {                       // drop scripts / event handlers from model output
    const doc = new DOMParser().parseFromString("<div>" + String(html || "") + "</div>", "text/html");
    doc.querySelectorAll("script,iframe,object,embed,link,meta,style,foreignObject").forEach(n => n.remove());
    doc.querySelectorAll("*").forEach(n => [...n.attributes].forEach(a => {
      if (/^on/i.test(a.name) || /javascript:/i.test(a.value)) n.removeAttribute(a.name);
    }));
    return doc.body.firstChild.innerHTML;
  }
  let katexReady = null;
  function loadKatex() {
    if (katexReady) return katexReady;
    const add = (tag, attrs) => new Promise((ok, bad) => { const e = document.createElement(tag); Object.assign(e, attrs); e.onload = ok; e.onerror = bad; document.head.appendChild(e); });
    const base = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/";
    katexReady = add("link", {rel: "stylesheet", href: base + "katex.min.css"})
      .then(() => add("script", {src: base + "katex.min.js"}))
      .then(() => add("script", {src: base + "contrib/auto-render.min.js"})).catch(() => null);
    return katexReady;
  }
  function math(el) {
    loadKatex().then(() => { try { renderMathInElement(el, {delimiters: [
      {left: "$$", right: "$$", display: true}, {left: "$", right: "$", display: false},
      {left: "\\(", right: "\\)", display: false}, {left: "\\[", right: "\\]", display: true}], throwOnError: false}); } catch (e) {} });
  }

  /* ---------- 3D models (three.js) ---------- */
  let THREE = null, threeLoad = null, scenes = [];
  function loadThree() {
    if (!threeLoad) threeLoad = import("https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js").then(m => (THREE = m)).catch(() => null);
    return threeLoad;
  }
  function label(text, color) {
    const c = document.createElement("canvas"), g = c.getContext("2d"); c.width = 256; c.height = 64;
    g.font = "bold 34px Segoe UI, sans-serif"; g.fillStyle = color || "#fff"; g.textAlign = "center"; g.fillText(String(text).slice(0, 16), 128, 44);
    const s = new THREE.Sprite(new THREE.SpriteMaterial({map: new THREE.CanvasTexture(c), transparent: true, depthTest: false}));
    s.scale.set(1.6, 0.4, 1); return s;
  }
  const V = a => new THREE.Vector3(+(a && a[0]) || 0, +(a && a[1]) || 0, +(a && a[2]) || 0);
  function build(box, spec) {
    const W = box.clientWidth || 460, H = box.clientHeight || 340;
    const renderer = new THREE.WebGLRenderer({antialias: true, alpha: true});
    renderer.setPixelRatio(Math.min(2, devicePixelRatio)); renderer.setSize(W, H); box.appendChild(renderer.domElement);
    const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(50, W / H, 0.1, 200);
    scene.add(new THREE.AmbientLight(0xffffff, 0.55)); const sun = new THREE.DirectionalLight(0xffffff, 1.1); sun.position.set(5, 8, 6); scene.add(sun);
    const grid = new THREE.GridHelper(12, 12, 0x335555, 0x1b2a2a); grid.position.y = -0.001; scene.add(grid);
    const objs = [];
    (spec.objects || []).slice(0, 40).forEach(o => {
      const col = new THREE.Color(o.color || "#4fe3ff"), mat = new THREE.MeshStandardMaterial({color: col, metalness: .2, roughness: .45});
      let m = null;
      try {
        switch (o.type) {
          case "sphere": m = new THREE.Mesh(new THREE.SphereGeometry(+o.r || .5, 32, 20), mat); break;
          case "box": { const s = o.size || [1, 1, 1]; m = new THREE.Mesh(new THREE.BoxGeometry(+s[0] || 1, +s[1] || 1, +s[2] || 1), mat); break; }
          case "cylinder": m = new THREE.Mesh(new THREE.CylinderGeometry(+o.r || .3, +o.r || .3, +o.h || 1, 32), mat); break;
          case "cone": m = new THREE.Mesh(new THREE.ConeGeometry(+o.r || .4, +o.h || 1, 32), mat); break;
          case "torus": m = new THREE.Mesh(new THREE.TorusGeometry(+o.r || 1, +o.tube || .08, 16, 64), mat); break;
          case "plane": { const s = o.size || [4, 4]; m = new THREE.Mesh(new THREE.PlaneGeometry(+s[0] || 4, +s[1] || 4), new THREE.MeshStandardMaterial({color: col, side: THREE.DoubleSide, transparent: true, opacity: .55})); m.rotation.x = -Math.PI / 2; break; }
          case "arrow": { const a = V(o.from), b = V(o.to), d = b.clone().sub(a), L = d.length() || 1;
            m = new THREE.ArrowHelper(d.normalize(), a, L, col.getHex(), Math.min(.5, L * .25), Math.min(.3, L * .15)); break; }
          case "line": { const pts = (o.points || []).map(V); if (pts.length > 1) m = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({color: col})); break; }
          case "curve": { const f = new Function("x", "with(Math){return (" + String(o.fn || "0").replace(/^\s*y\s*=/, "") + ")}"); const pts = [];
            const a = +o.from || -3, b = +o.to || 3; for (let i = 0; i <= 120; i++) { const x = a + (b - a) * i / 120, y = f(x); if (isFinite(y)) pts.push(new THREE.Vector3(x, y, 0)); }
            if (pts.length > 1) m = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({color: col})); break; }
        }
      } catch (e) { m = null; }
      if (!m) { objs.push(null); return; }
      if (o.pos && o.type !== "arrow") m.position.copy(V(o.pos));
      if (o.label) { const l = label(o.label, o.color); l.position.set(0, (+o.r || +o.h / 2 || .6) + .45, 0);
        if (o.type === "arrow") { l.position.copy(V(o.to)).add(new THREE.Vector3(0, .35, 0)); scene.add(l); } else m.add(l); }
      scene.add(m); objs.push(m);
    });
    const motions = (spec.motion || []).filter(k => objs[k.target]).map(k => ({...k, home: objs[k.target].position.clone(), obj: objs[k.target], trail: []}));
    let r = 9, th = .8, ph = 1.1; const c0 = spec.camera ? V(spec.camera) : null;
    if (c0) { r = c0.length() || 9; th = Math.atan2(c0.x, c0.z); ph = Math.acos(Math.max(-1, Math.min(1, c0.y / r))); }
    let drag = null;
    renderer.domElement.addEventListener("pointerdown", e => { drag = [e.clientX, e.clientY]; renderer.domElement.setPointerCapture(e.pointerId); });
    renderer.domElement.addEventListener("pointermove", e => { if (!drag) return; th -= (e.clientX - drag[0]) * .01; ph = Math.max(.15, Math.min(3, ph - (e.clientY - drag[1]) * .01)); drag = [e.clientX, e.clientY]; });
    renderer.domElement.addEventListener("pointerup", () => drag = null);
    renderer.domElement.addEventListener("wheel", e => { e.preventDefault(); r = Math.max(2, Math.min(40, r * (e.deltaY > 0 ? 1.1 : .9))); }, {passive: false});
    const hint = document.createElement("div"); hint.className = "hint"; hint.textContent = "drag to rotate · scroll to zoom"; box.appendChild(hint);
    const t0 = performance.now();
    const item = {alive: true, renderer};
    (function loop(now) {
      if (!item.alive) return;
      const t = (now - t0) / 1000;
      if (!drag) th += .002;
      motions.forEach(k => {
        const p = k.obj.position, s = +k.speed || 1;
        if (k.kind === "orbit") { const c = V(k.center), R = +k.radius || 3; p.set(c.x + R * Math.cos(t * s), c.y, c.z + R * Math.sin(t * s)); }
        else if (k.kind === "spin") k.obj.rotation.y = t * s;
        else if (k.kind === "oscillate") { const ax = k.axis === "x" ? "x" : k.axis === "z" ? "z" : "y"; p[ax] = k.home[ax] + (+k.amplitude || 1) * Math.sin(t * s); }
        else if (k.kind === "projectile") { const v = V(k.v), g = +k.g || 9.8, T = Math.max(.5, 2 * v.y / g); let tt = t % (T + .6); if (tt > T) tt = T;
          p.set(k.home.x + v.x * tt, Math.max(k.home.y, k.home.y + v.y * tt - .5 * g * tt * tt), k.home.z + v.z * tt); }
      });
      cam.position.set(r * Math.sin(ph) * Math.sin(th), r * Math.cos(ph), r * Math.sin(ph) * Math.cos(th)); cam.lookAt(0, 0, 0);
      renderer.render(scene, cam); requestAnimationFrame(loop);
    })(t0);
    scenes.push(item);
  }

  /* ---------- drawing the lesson ---------- */
  let shownId = -1, lesson = null;
  function draw(L) {
    scenes.forEach(s => { s.alive = false; try { s.renderer.dispose(); } catch (e) {} }); scenes = [];
    lesson = L;
    document.getElementById("bTitle").textContent = L.title || "Lesson";
    document.getElementById("bQ").textContent = L.question ? "Question: " + L.question : "";
    const box = document.getElementById("bSteps"); box.innerHTML = "";
    /* HAND_MODE_PATCH: show a dropped picture at the top of the board */
    const di = window._droppedImg;
    if (di && (L.question || "").includes(di.name)) {
      const im = document.createElement("img"); im.src = di.url;
      im.style.cssText = "display:block;max-width:100%;max-height:38vh;margin:0 0 16px;border-radius:6px;border:1px solid rgba(255,255,255,.2)";
      box.appendChild(im);
    }
    (L.steps || []).forEach((s, i) => {
      const d = document.createElement("div"); d.className = "step"; d.dataset.i = i;
      d.innerHTML = `<div class="n">STEP ${i + 1}</div><div class="row"><div class="txt">${clean(s.board)}</div>${(s.svg || s.scene) ? '<div class="fig"></div>' : ""}</div>`;
      const fig = d.querySelector(".fig");
      if (fig && s.svg) fig.innerHTML = clean(s.svg);
      if (fig && s.scene) { const t = document.createElement("div"); t.className = "three"; fig.appendChild(t); d._scene = [t, s.scene]; }
      box.appendChild(d); math(d);
    });
    const a = document.createElement("div"); a.className = "ans"; a.innerHTML = "<b>Answer:</b> " + clean(L.answer || ""); box.appendChild(a); math(a);
    if ((L.summary || []).length) {
      const m = document.createElement("div"); m.className = "sum";
      m.innerHTML = "<h3>SUMMARY</h3><ul>" + L.summary.map(x => "<li>" + clean(x) + "</li>").join("") + "</ul>";
      box.appendChild(m); math(m);
    }
  }
  /* ---------- the teacher pet ---------- */
  const dim = document.createElement("div"); dim.id = "studyDim"; document.body.appendChild(dim);
  const teacher = document.createElement("div"); teacher.id = "teacher";
  teacher.innerHTML = '<div class="bubble" id="tBubble"></div><iframe id="tPet" src="pet.html?embed=1&mood=listening" title="teacher"></iframe><div class="name">TEACHER JARVIS</div>';
  document.body.appendChild(teacher);
  let tMood = "listening", tSay = "";
  setInterval(() => { try { document.getElementById("tPet").contentWindow.postMessage({embed: true, mood: tMood, spin: 0}, "*"); } catch (e) {} }, 300);
  function teach(mood, say) {
    tMood = mood;
    const b = document.getElementById("tBubble");
    if (say !== tSay) { tSay = say; b.textContent = say; }
    b.classList.toggle("on", !!say);
  }
  function reveal(step, status) {
    const box = document.getElementById("bSteps");
    box.querySelectorAll(".step").forEach(d => {
      const i = +d.dataset.i, show = i <= step || status === "done";
      d.classList.toggle("shown", show); d.classList.toggle("now", i === step && status !== "done"); d.classList.toggle("past", i < step && status !== "done");
      if (show && d._scene) { const [el, spec] = d._scene; d._scene = null; loadThree().then(() => THREE && build(el, spec)); }
    });
    const ans = box.querySelector(".ans"); if (ans) ans.classList.toggle("shown", status === "done");
    const sum = box.querySelector(".sum"); if (sum) sum.classList.toggle("shown", status === "done");
    const cur = box.querySelector(".step.now") || (status === "done" ? (sum || ans) : null);
    if (status === "done") teach("teaching", (lesson && lesson.summary_say) || "That's the lesson. Ask me your next question!");
    else teach("teaching", ((lesson && lesson.steps[step]) || {}).say || "");
    if (cur) cur.scrollIntoView({block: "nearest", behavior: "smooth"});
  }

  window.StudyBoard = {
    update(s) {
      const on = !!s.study;
      board.classList.toggle("on", on); document.documentElement.classList.toggle("studying", on);
      if (!on) return;
      if (!s.lesson_status) teach("listening", "Ask me any question. I'll teach you on the board!");
      if (s.lesson_status === "thinking") {
        teach("teaching", "Hmm, let me think about that...");
        if (shownId !== "thinking") { shownId = "thinking"; document.getElementById("bTitle").textContent = "Thinking...";
          document.getElementById("bQ").textContent = s.lesson_question ? "Question: " + s.lesson_question : "";
          document.getElementById("bSteps").innerHTML = '<div class="think">Preparing your lesson<i>...</i></div>'; }
        return;
      }
      if (s.lesson && s.lesson_id !== shownId) { shownId = s.lesson_id; draw(s.lesson); }
      if (lesson) reveal(+s.lesson_step || 0, s.lesson_status);
    }
  };
})();
