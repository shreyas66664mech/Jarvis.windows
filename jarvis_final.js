/* FINAL_PATCH (25 Dec 2026): the same upgrades as Windows JARVIS.
   1. FAST: if Gemini has not answered in 5 s, a second copy of the request is sent; the first answer wins
      and the other one is cancelled (Google is sometimes slow for one request but quick for the next).
   2. STOP: "okay stop Jarvis", "Jarvis take rest", "shut down Jarvis" work inside short sentences.
   3. SITE SEARCH: "go to amazon and search iphone 15", "search inception on imdb", "open wikipedia and search moon".
   4. VOICE RING: 72 dots around the robot react to your voice (cyan), JARVIS's voice (wave), thinking (comet).
   5. POLISH: short start-up intro, status pill above the robot, mode pop-ups, recent chat history.
   6. "What's new" in help. */
(() => {
  "use strict";
  const has = n => { try { return typeof eval(n) !== "undefined"; } catch { return false; } };
  const g = n => { try { return eval(n); } catch { return undefined; } };

  /* ---------------- 1. hedged Gemini requests ---------------- */
  const realFetch = window.fetch.bind(window);
  function hedged(url, opt) {
    const outer = opt && opt.signal, t0 = performance.now();
    return new Promise((resolve, reject) => {
      let done = false, fails = 0, second = null, lastErr = null;
      const ctls = [];
      const finish = (ok, v, mine) => {
        if (done) return; done = true; clearTimeout(second);
        ctls.forEach(c => { if (c !== mine) try { c.abort(); } catch {} });
        console.log(`JARVIS: Gemini ${ok ? "answered" : "failed"} in ${((performance.now() - t0) / 1000).toFixed(1)}s (${ctls.length} request${ctls.length > 1 ? "s" : ""})`);
        ok ? resolve(v) : reject(v);
      };
      const fire = () => {
        const c = new AbortController(); ctls.push(c);
        realFetch(url, Object.assign({}, opt, {signal: c.signal})).then(r => {
          if (!r.ok && r.status >= 500 && ctls.length < 2) { fire(); return; }   // server hiccup: ask again at once
          finish(true, r, c);
        }).catch(e => {
          if (done) return; lastErr = e; fails++;
          if (ctls.length < 2) { clearTimeout(second); fire(); }
          else if (fails >= ctls.length) finish(false, lastErr, null);
        });
      };
      fire();
      second = setTimeout(() => { if (!done && ctls.length < 2) { console.log("JARVIS: Gemini slow after 5s; sending a second request"); fire(); } }, 5000);
      if (outer) {
        if (outer.aborted) finish(false, new DOMException("Aborted", "AbortError"), null);
        outer.addEventListener("abort", () => finish(false, new DOMException("Aborted", "AbortError"), null));
      }
    });
  }
  window.fetch = function (url, opt) {
    const u = typeof url === "string" ? url : (url && url.url) || "";
    if (u.indexOf("generativelanguage.googleapis.com") >= 0 && /:generateContent/.test(u) && opt && /post/i.test(opt.method || "")) return hedged(u, opt);
    return realFetch(url, opt);
  };

  /* ---------------- 2 + 3. commands ---------------- */
  const STOP_RE = /\b(stop|exit|quit|close|shut ?down|turn off|switch off)\s+(the\s+)?jarvis\b|\bjarvis\s+(stop|exit|quit|shut ?down|off|take (a )?rest|go to sleep|sleep now)\b|^(take (a )?rest|go to sleep)( jarvis)?$/;
  function isStop(text) {
    let t = String(text || "").toLowerCase().replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim();
    t = t.replace(/^(ok|okay|now|please|hey|then|so)\s+/, "");
    return t.split(" ").length <= 6 && STOP_RE.test(t) && !/\b(don t|do not|never)\b/.test(t);
  }
  const SITES = {
    "google": "https://www.google.com/search?q={}", "youtube": "https://www.youtube.com/results?search_query={}",
    "amazon": "https://www.amazon.in/s?k={}", "flipkart": "https://www.flipkart.com/search?q={}",
    "wikipedia": "https://en.wikipedia.org/w/index.php?search={}", "imdb": "https://www.imdb.com/find/?q={}",
    "github": "https://github.com/search?q={}", "netflix": "https://www.netflix.com/search?q={}",
    "prime video": "https://www.primevideo.com/search/ref=atv_nb_sug?phrase={}", "hotstar": "https://www.hotstar.com/in/explore?search_query={}",
    "jiohotstar": "https://www.hotstar.com/in/explore?search_query={}", "spotify": "https://open.spotify.com/search/{}",
    "instagram": "https://www.instagram.com/explore/search/keyword/?q={}", "maps": "https://www.google.com/maps/search/{}",
    "google maps": "https://www.google.com/maps/search/{}", "images": "https://www.google.com/search?tbm=isch&q={}",
    "bing": "https://www.bing.com/search?q={}", "chatgpt": "https://chatgpt.com/?q={}", "stack overflow": "https://stackoverflow.com/search?q={}"
  };
  function siteSearch(text) {
    let t = String(text || "").toLowerCase().replace(/[.!?]+$/, "").trim();
    for (let i = 0; i < 4; i++) t = t.replace(/^(hey jarvis|jarvis|okay|ok|now|please|can you|could you|i want to|just)[ ,]+/, "");
    let m = t.match(/^(?:go to|open)\s+(?:the\s+)?(.+?)(?:\.com|\.in|\.org)?\s+(?:and|then)\s+search(?: for)?\s+(.+)$/), site, q;
    if (m) { site = m[1]; q = m[2]; }
    else if ((m = t.match(/^search(?: for)?\s+(.+?)\s+(?:on|in)\s+(?:the\s+)?(.+?)(?:\.com|\.in|\.org)?$/))) { site = m[2]; q = m[1]; }
    else return null;
    site = site.trim();
    let url = SITES[site] || (/^(web|internet|net)$/.test(site) ? SITES.google : null);
    if (!url) { const dom = site.replace(/\s+/g, ""); url = "https://www.google.com/search?q=" + encodeURIComponent("site:" + (dom.includes(".") ? dom : dom + ".com") + " ") + "{}"; }
    return {site, q, url: url.replace("{}", encodeURIComponent(q))};
  }

  if (has("handle")) {
    const _h = handle;
    handle = async function (text, tapAt = 0) {
      const raw = String(text || "").trim();
      if (isStop(raw)) return _h.call(this, "stop jarvis", tapAt);          // the built-in full stop (goodbye + sleep)
      const s = siteSearch(raw);
      if (s) {
        try { g("you")(raw); } catch {}
        const msg = `Searching ${s.q} on ${s.site}.`;
        const AJx = g("AJ");
        if (AJx && AJx.open) { AJx.open(s.url); }
        else if (has("showActions")) { if (!showActions([["⌕ " + s.site.toUpperCase() + ": " + s.q.toUpperCase(), s.url]], tapAt)) {} }
        else window.open(s.url, "_blank", "noopener");
        try { g("say")(msg + (AJx ? "" : (tapAt ? "" : " Tap the button to open it."))); g("speak")(msg, "en-IN"); } catch {}
        return;
      }
      return _h.apply(this, arguments);
    };
  }

  /* ---------------- 6. help ---------------- */
  try {
    if (has("HELP") && Array.isArray(HELP)) HELP.unshift(["✨ WHAT'S NEW",
      "Faster answers (slow requests are re-sent after 5 s). “Go to Amazon and search iPhone 15”, “Search Inception on IMDb”. " +
      "“Okay stop Jarvis” / “Jarvis take rest” to switch me off. Owner check: “learn my face” lets me know you by face too (stays on this device). " +
      "The ring around the robot moves with your voice."]);
  } catch {}

  /* ---------------- 4. voice ring ---------------- */
  const orb = document.getElementById("orb");
  if (orb) {
    const cv = document.createElement("canvas"); cv.id = "voiceRing";
    const st = document.createElement("style");
    st.textContent = `#voiceRing{position:absolute;left:50%;top:50%;width:136%;height:136%;transform:translate(-50%,-50%);pointer-events:none;z-index:3}
#jPill{position:absolute;left:50%;top:4px;transform:translateX(-50%);z-index:6;display:flex;gap:8px;align-items:center;padding:4px 12px;border:1px solid rgba(79,227,255,.45);border-radius:20px;background:rgba(2,12,20,.78);font:700 11px var(--head,sans-serif);letter-spacing:.12em;color:#bff4ff;white-space:nowrap;pointer-events:none;max-width:92%;overflow:hidden;text-overflow:ellipsis}
#jPill i{width:8px;height:8px;border-radius:50%;background:#2dff7a;box-shadow:0 0 8px #2dff7a;flex:none;animation:jpb 1.6s infinite}
#jPill.think i{background:#ffd23f;box-shadow:0 0 8px #ffd23f}#jPill.err i{background:#ff3b4a;box-shadow:0 0 8px #ff3b4a}#jPill.off i{background:#667;box-shadow:none;animation:none}
@keyframes jpb{50%{opacity:.35}}
#jToast{position:fixed;left:50%;top:14px;transform:translate(-50%,-140%);z-index:9999;padding:10px 22px;border:1px solid var(--cy,#4fe3ff);border-radius:6px;background:rgba(2,14,24,.92);color:#e8fbff;font:700 13px var(--head,sans-serif);letter-spacing:.16em;box-shadow:0 0 18px rgba(79,227,255,.35);transition:transform .35s ease;pointer-events:none}
#jToast.on{transform:translate(-50%,0)}
#jHist{max-height:76px;overflow:auto;font:12px var(--body,sans-serif);opacity:.75;margin-bottom:4px}
#jHist div{padding:1px 0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#jHist .u{color:#7fe9ff}#jHist .j{color:#ffd0d4}
#jBoot{position:fixed;inset:0;z-index:99999;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;background:radial-gradient(circle,#061a26 0%,#01060a 75%);transition:opacity .45s;cursor:pointer}
#jBoot .r{width:120px;height:120px;border-radius:50%;border:3px solid transparent;border-top-color:#4fe3ff;border-right-color:#ff2d3d;animation:jbs .9s linear infinite;box-shadow:0 0 30px rgba(79,227,255,.25)}
#jBoot b{font:800 22px var(--head,sans-serif);letter-spacing:.45em;color:#bff4ff}#jBoot u{display:block;width:200px;height:3px;background:#0b2a38;text-decoration:none;overflow:hidden}
#jBoot u:after{content:"";display:block;height:100%;width:100%;background:linear-gradient(90deg,#4fe3ff,#ff2d3d);animation:jbl 1.2s ease-out forwards;transform:translateX(-100%)}
@keyframes jbs{to{transform:rotate(360deg)}}@keyframes jbl{to{transform:none}}
@media (prefers-reduced-motion:reduce){#jBoot{display:none}}`;
    document.head.appendChild(st); orb.appendChild(cv);
    const c = document.getElementById("c") || orb.parentElement;
    const pill = document.createElement("div"); pill.id = "jPill"; pill.innerHTML = "<i></i><span>STANDING BY</span>";
    c.appendChild(pill);
    const gx = cv.getContext("2d"), N = 72;
    let micS = 0, spkS = 0, last = 0, lastDraw = 0;
    const themeCol = () => (getComputedStyle(document.documentElement).getPropertyValue("--red") || "").trim() || "#ff2d3d";
    function draw(now) {
      requestAnimationFrame(draw);
      if (document.hidden || now - lastDraw < 33) return;                 // ~30 fps, nothing while hidden
      lastDraw = now;
      const W = cv.clientWidth, H = cv.clientHeight; if (!W) return;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      if (cv.width !== Math.round(W * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
      gx.setTransform(dpr, 0, 0, dpr, 0, 0); gx.clearRect(0, 0, W, H);
      const s = now / 1000, dt = Math.min(.1, s - last); last = s;
      const VE = window.VoiceEngine, st0 = VE && VE.stats;
      const speaking = !!g("speakingNow");
      const lvl = st0 && VE.running ? Math.min(1, (st0.level || 0) * 9) * (st0.vad > .35 ? 1 : .35) : 0;
      const you = speaking ? 0 : Math.min(1, Math.pow(lvl, .6) * 1.6);
      micS += (you - micS) * Math.min(1, dt * 14);
      spkS += ((speaking ? 1 : 0) - spkS) * Math.min(1, dt * 6);
      const stat = (document.getElementById("stat") || {}).textContent || "";
      const think = /PROCESS|THINK|HEARING|WORK/i.test(stat);
      const cx = W / 2, cy = H / 2, R = Math.min(W, H) * .37, tc = themeCol(), cyan = micS > .05;
      for (let i = 0; i < N; i++) {
        const a = i / N * Math.PI * 2 - Math.PI / 2;
        const n = Math.sin(i * 1.7 + s * 9) * Math.sin(i * .53 - s * 5.3);
        let r = R + Math.sin(s * 1.4 + i * .2) * 1.5 + micS * (6 + 22 * Math.abs(n)) + spkS * (4 + 8 * Math.sin(i * .45 + s * 11));
        let size = 1.5 + micS * 2.2 * Math.abs(n) + spkS * 1.1, alpha = .55 + micS * .45 + spkS * .4;
        if (think && micS < .05 && spkS < .05) { const d = ((i / N - (s * .6) % 1) + 1) % 1, b = Math.max(0, 1 - d * 6); size += b * 2.4; alpha = .3 + b * .7; r += b * 4; }
        gx.beginPath(); gx.arc(cx + Math.cos(a) * r, cy + Math.sin(a) * r, size, 0, Math.PI * 2);
        gx.globalAlpha = Math.min(1, alpha); gx.fillStyle = cyan ? "#4fe3ff" : tc; gx.fill();
      }
      gx.globalAlpha = 1;
    }
    requestAnimationFrame(draw);

    /* ---------------- 5. status pill, mode toasts, history ---------------- */
    const toast = document.createElement("div"); toast.id = "jToast"; document.body.appendChild(toast);
    let tT = 0;
    const showToast = m => { toast.textContent = m; toast.classList.add("on"); clearTimeout(tT); tT = setTimeout(() => toast.classList.remove("on"), 2200); };
    let prev = null;
    setInterval(() => {
      const stat = ((document.getElementById("stat") || {}).textContent || "").trim();
      const V = g("V6") || {}, modes = {GUEST: !!V.guest, STUDY: !!g("study"), HAND: !!V.hand};
      const mode = Object.keys(modes).filter(k => modes[k]).join(" + ");
      pill.className = /ERROR|OFFLINE|ALARM/i.test(stat) ? (/OFFLINE/i.test(stat) ? "off" : "err") : /PROCESS|THINK|HEARING|WORK|RECORD/i.test(stat) ? "think" : "";
      pill.querySelector("span").textContent = (/PROCESS|THINK/i.test(stat) ? "THINKING…" : stat || "STANDING BY") + (mode ? " · " + mode + " MODE" : "");
      if (prev) for (const k in modes) if (modes[k] !== prev[k]) showToast(k + " MODE " + (modes[k] ? "ENGAGED" : "OFF"));
      prev = modes;
    }, 500);
    const chat = document.getElementById("chat"), youEl = document.getElementById("you"), msgEl = document.getElementById("msg");
    if (chat && youEl && msgEl) {
      const hist = document.createElement("div"); hist.id = "jHist"; chat.insertBefore(hist, chat.firstChild);
      let lastU = "", lastJ = "";
      const push = (cls, t) => {
        t = String(t || "").replace(/^(SHREYAS|GUEST|YOU)\s*:\s*/i, "").trim(); if (!t) return;
        const d = document.createElement("div"); d.className = cls; d.textContent = (cls === "u" ? "▸ " : "◂ ") + t;
        hist.appendChild(d); while (hist.children.length > 16) hist.removeChild(hist.firstChild); hist.scrollTop = 1e6;
      };
      new MutationObserver(() => {
        const u = youEl.textContent.trim(), j = msgEl.textContent.trim();
        if (lastU && u !== lastU) push("u", lastU);
        if (lastJ && j !== lastJ) push("j", lastJ);
        lastU = u; lastJ = j;
      }).observe(chat, {childList: true, characterData: true, subtree: true});
    }
  }

  /* short start-up intro (once per visit, tap to skip, never longer than 1.5 s) */
  try {
    if (!sessionStorage.getItem("jarvis.boot")) {
      sessionStorage.setItem("jarvis.boot", "1");
      const b = document.createElement("div"); b.id = "jBoot"; b.innerHTML = "<div class='r'></div><b>J.A.R.V.I.S.</b><u></u>";
      document.body.appendChild(b);
      const end = () => { b.style.opacity = "0"; setTimeout(() => b.remove(), 460); };
      b.addEventListener("click", end); document.addEventListener("keydown", end, {once: true});
      setTimeout(end, 1300);
    }
  } catch {}

  window.JarvisFinal = {isStop, siteSearch};
})();
