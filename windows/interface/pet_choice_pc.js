/* ROBOT PETS in the PC dashboard: if the owner picked the boy or girl robot (pet_choice.json, shown in
   get_state().pet), the dragon iframes become robot_pet.html and get expressions from JARVIS's state. */
(function () {
  const GLB = {boy: true, girl: false};   // true = real 3D model (models3d/<who>.glb)
  let pet = "", lastMsg = "", msgAt = 0, lastStatus = "", wokeAt = 0, s = {};
  const ANGRY = /recogni[sz]e your voice|not recogni[sz]ed?|only take commands|only my owner|couldn'?t|could not|error|failed|not allowed|blocked/i;
  const DONE = /^(done|opening|opened|sent|saved|playing|reminder set|alarm set|i'?ve |added|turned (on|off)|all set|great)/i;
  function swap() {
    document.querySelectorAll("iframe").forEach(f => {
      const src = f.getAttribute("src") || "";
      if (pet === "boy" || pet === "girl") {
        if (/^pet\.html/.test(src)) { f.dataset.dragon = src; f.setAttribute("src", (GLB[pet] ? "robot_glb.html" : "robot_pet.html") + "?embed=1&who=" + pet); }
        else if (/^robot(3d|_pet|_glb)\.html/.test(src) && !src.includes("who=" + pet)) f.setAttribute("src", (GLB[pet] ? "robot_glb.html" : "robot_pet.html") + "?embed=1&who=" + pet);
      } else if (/^robot(3d|_pet|_glb)\.html/.test(src)) f.setAttribute("src", f.dataset.dragon || "pet.html?embed=1&mood=awake");
    });
  }
  new MutationObserver(() => { if (pet === "boy" || pet === "girl") swap(); }).observe(document.body, {childList: true, subtree: true});
  function expr() {
    const now = Date.now(), st = String(s.status || "");
    if (/LISTENING/i.test(st) && !/LISTENING/i.test(lastStatus)) wokeAt = now;
    lastStatus = st;
    const m = String(s.jarvis || "");
    if (m && m !== lastMsg) { lastMsg = m; msgAt = now; }
    const talking = now - msgAt < Math.min(12000, 1000 + m.length * 70);
    if (s.alarm && s.alarm.on) return ["surprised", talking];
    if (/PROCESSING|THINKING|WORKING/i.test(st)) return ["thinking", false];
    if (talking && ANGRY.test(m)) return ["angry", true];
    if (s.study) return [talking ? "confident" : "thinking", talking];
    if (talking && DONE.test(m.trim())) return ["excited", true];
    if (talking) return ["happy", true];
    if (/STOP|OFFLINE/i.test(st)) return ["sleepy", false];
    if (now - wokeAt < 1400) return ["surprised", false];
    if (/LISTENING/i.test(st) && now - wokeAt < 10000) return ["curious", false];
    return ["happy", false];
  }
  async function poll() {
    try { s = await window.pywebview.api.get_state(); } catch (e) { return; }
    if ((s.pet || "") !== pet) { pet = s.pet || ""; swap(); }
  }
  function tick() {
    if (pet !== "boy" && pet !== "girl") return;
    const [e, talking] = expr();
    document.querySelectorAll("iframe").forEach(f => {
      if (/^robot(3d|_pet|_glb)\.html/.test(f.getAttribute("src") || "")) try { f.contentWindow.postMessage({embed: true, expr: e, talking}, "*"); } catch (er) {}
    });
  }
  function start() { poll(); setInterval(poll, 700); setInterval(tick, 400); }
  if (window.pywebview && window.pywebview.api) start(); else window.addEventListener("pywebviewready", start);
})();
