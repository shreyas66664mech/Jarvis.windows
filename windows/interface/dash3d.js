/* 3D DASHBOARD: the HUD curves around you like a cockpit, and you can move it.
   drag empty space = turn the whole HUD in 3D · wheel = zoom (or scroll inside a panel)
   drag the robot  = spin the pet · double-click = reset · the "3D" button switches it off/on.
   Works with Hand Mode: pinch-drag = drag, two-hand zoom = wheel. */
(() => {
  const app = document.getElementById("app");
  if (!app) return;
  const css = `
html.d3 body{perspective:1500px;perspective-origin:50% 45%}
html.d3 #app{transform-style:preserve-3d;transition:transform .08s linear;will-change:transform}
html.d3 #app > *{transform-style:preserve-3d;transition:transform .5s cubic-bezier(.2,.8,.2,1)}
html.d3 #l{transform:rotateY(24deg) translateZ(30px);transform-origin:100% 50%}
html.d3 #r{transform:rotateY(-24deg) translateZ(30px);transform-origin:0% 50%}
html.d3 #hd{transform:rotateX(-14deg) translateZ(40px);transform-origin:50% 100%}
html.d3 #hl{transform:rotateY(24deg) rotateX(-10deg);transform-origin:100% 100%}
html.d3 #hr{transform:rotateY(-24deg) rotateX(-10deg);transform-origin:0% 100%}
html.d3 #b{transform:rotateX(20deg) translateZ(40px);transform-origin:50% 0%}
html.d3 #c{transform:translateZ(110px)}
html.d3 .pnl{transition:transform .35s cubic-bezier(.2,.8,.2,1),box-shadow .35s;transform:translateZ(10px)}
html.d3 .pnl:hover{transform:translateZ(46px) scale(1.02);box-shadow:0 0 32px rgba(var(--rgb),.45),0 24px 40px rgba(0,0,0,.6)}
html.d3 #orb{box-shadow:0 0 70px rgba(var(--rgb),.35)}
#d3grip{position:absolute;inset:6%;border-radius:50%;z-index:5;cursor:grab;background:transparent}
#d3grip:active{cursor:grabbing}
#d3btn{position:fixed;left:12px;bottom:10px;z-index:270;font:700 11px "Orbitron",sans-serif;letter-spacing:.12em;padding:6px 10px;
  border:1.5px solid var(--red);background:rgba(0,0,0,.6);color:var(--ink,#fff);border-radius:4px;cursor:pointer}
#d3floor{position:fixed;left:-20vw;right:-20vw;bottom:-6vh;height:46vh;z-index:-1;pointer-events:none;display:none;
  background:linear-gradient(rgba(var(--rgb),.22) 1px,transparent 1px) 0 0/60px 60px,linear-gradient(90deg,rgba(var(--rgb),.22) 1px,transparent 1px) 0 0/60px 60px;
  transform:perspective(600px) rotateX(72deg);transform-origin:50% 100%;
  -webkit-mask-image:linear-gradient(transparent,#000 60%);mask-image:linear-gradient(transparent,#000 60%)}
html.d3 #d3floor{display:block}`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  const floor = document.createElement("div"); floor.id = "d3floor"; document.body.prepend(floor);
  /* VOICE_ONLY_MODES_PATCH: no button - "3D mode on / off" by voice; the state comes from JARVIS */
  const setOn = on => { document.documentElement.classList.toggle("d3", on); if (!on) app.style.transform = ""; };
  let on3d = true;
  setOn(on3d);
  window.Dash3D = { update(s) { if (typeof s.d3 === "boolean" && s.d3 !== on3d) { on3d = s.d3; setOn(on3d); } } };

  /* ---- view: drag rotation + parallax from the cursor + zoom ---- */
  let ry = 0, rx = 0, zoom = 1, px = 0, py = 0, drag = null;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const busyTarget = t => t.closest && t.closest("input,textarea,button,select,a,.tile,#board,#teacher,#helpBox,#keyBox,#alarmBox,#handBox,#d3btn,#d3grip");
  function apply() {
    if (!on3d) return;
    app.style.transform = `translateZ(${(zoom - 1) * 500}px) rotateX(${rx + py}deg) rotateY(${ry + px}deg)`;
  }
  window.addEventListener("mousemove", e => {
    px = (e.clientX / innerWidth - .5) * 7; py = -(e.clientY / innerHeight - .5) * 5;
    if (drag) { ry = clamp(drag.ry + (e.clientX - drag.x) * .12, -40, 40); rx = clamp(drag.rx - (e.clientY - drag.y) * .1, -22, 22); }
    apply();
  });
  window.addEventListener("mousedown", e => {
    if (!on3d || e.button !== 0 || busyTarget(e.target)) return;
    drag = {x: e.clientX, y: e.clientY, ry, rx};
  });
  window.addEventListener("mouseup", () => drag = null);
  window.addEventListener("dblclick", e => { if (busyTarget(e.target)) return; ry = rx = 0; zoom = 1; apply(); });
  window.addEventListener("wheel", e => {
    if (!on3d || busyTarget(e.target)) return;
    // let a panel scroll if it can
    for (let n = e.target; n && n !== document.body; n = n.parentElement)
      if (n.scrollHeight > n.clientHeight + 2 && /(auto|scroll)/.test(getComputedStyle(n).overflowY)) return;
    zoom = clamp(zoom * (e.deltaY > 0 ? .94 : 1.06), .7, 1.35); apply();
  }, {passive: true});

  /* ---- drag the robot to spin it (with momentum) ---- */
  const orb = document.getElementById("orb"), pet = document.getElementById("pet");
  if (orb && pet) {
    const grip = document.createElement("div"); grip.id = "d3grip"; grip.title = "Drag to spin me"; orb.appendChild(grip);
    let g = null, vel = 0;
    const send = d => { try { pet.contentWindow.postMessage({yawDelta: d}, "*"); } catch (e) {} };
    grip.addEventListener("pointerdown", e => { g = {x: e.clientX, t: performance.now()}; vel = 0; grip.setPointerCapture(e.pointerId); e.stopPropagation(); });
    grip.addEventListener("pointermove", e => { if (!g) return; const d = (e.clientX - g.x) * .012, now = performance.now();
      vel = d / Math.max(1, now - g.t) * 16; g = {x: e.clientX, t: now}; send(d); });
    grip.addEventListener("pointerup", () => { g = null; });
    (function spin() { if (!g && Math.abs(vel) > .001) { send(vel); vel *= .95; } requestAnimationFrame(spin); })();
  }
})();
