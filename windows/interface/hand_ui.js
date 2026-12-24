/* HAND MODE panel (camera preview with hand skeleton) + drop a file on the dashboard -> lesson. */
(() => {
  const css = `
#handBox{position:fixed;right:14px;top:44px;width:250px;z-index:260;display:none;border:1.5px solid var(--red,#b44dff);border-radius:8px;/* MODES_PATCH */
  background:rgba(2,12,6,.85);box-shadow:0 0 18px rgba(var(--rgb,180,77,255),.45);overflow:hidden;font:700 11px "Orbitron",sans-serif;color:#9dffc4;letter-spacing:.1em}
#handBox.on{display:block}
#handBox .h{display:flex;justify-content:space-between;padding:5px 9px;border-bottom:1px solid rgba(var(--rgb,180,77,255),.4)}
#handBox .h i{font-style:normal;color:var(--red3,#d18bff);animation:hblink 1.2s infinite}
#handBox img{display:block;width:100%;aspect-ratio:4/3;background:#020}
#handBox .g{padding:5px 9px;color:#fff;font-size:10px;min-height:14px}
@keyframes hblink{50%{opacity:.25}}
#dropZone{position:fixed;inset:0;z-index:300;display:none;align-items:center;justify-content:center;background:rgba(0,0,0,.55);
  color:#ffd84d;font:700 28px "Kalam",cursive;border:4px dashed #ffd84d}
#dropZone.on{display:flex}`;
  const st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  const box = document.createElement("div"); box.id = "handBox";
  box.innerHTML = '<div class="h"><span>HAND MODE</span><i>● LIVE</i></div><img id="handImg" alt=""><div class="g" id="handG"></div>';
  document.body.appendChild(box);
  const dz = document.createElement("div"); dz.id = "dropZone"; dz.textContent = "Drop it here - I will teach it on the board";
  document.body.appendChild(dz);

  const api = () => window.pywebview && window.pywebview.api;
  let busy = false;
  setInterval(async () => {
    const a = api(); if (!a || !a.get_hand || busy) return;
    busy = true;
    try {
      const h = await a.get_hand();
      box.classList.toggle("on", !!h.on);
      if (h.on && h.img) document.getElementById("handImg").src = "data:image/jpeg;base64," + h.img;
      document.getElementById("handG").textContent = h.gesture || "";
    } catch (e) {} finally { busy = false; }
  }, 110);

  /* ---- drag a file onto the dashboard ---- */
  let depth = 0;
  document.addEventListener("dragenter", e => { e.preventDefault(); depth++; dz.classList.add("on"); });
  document.addEventListener("dragleave", e => { depth = Math.max(0, depth - 1); if (!depth) dz.classList.remove("on"); });
  document.addEventListener("dragover", e => e.preventDefault());
  document.addEventListener("drop", e => {
    e.preventDefault(); depth = 0; dz.classList.remove("on");
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!f) return;
    if (f.size > 15 * 1024 * 1024) { alert("That file is too big (max 15 MB)."); return; }
    const r = new FileReader();
    r.onload = () => {
      const url = String(r.result), b64 = url.slice(url.indexOf(",") + 1);
      if ((f.type || "").startsWith("image/")) window._droppedImg = {name: f.name, url};
      const a = api(); if (a && a.drop_file) a.drop_file(f.name, f.type || "", b64);
    };
    r.readAsDataURL(f);
  });
})();
