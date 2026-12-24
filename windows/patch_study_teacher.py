"""STUDY MODE v2:
 - board is a smaller window (dashboard still visible behind it)
 - the pet stands next to the board as the TEACHER: it turns to the board,
   nods while talking, and shows what it says in a speech bubble
 - at the end: Answer + Summary box, and JARVIS speaks the summary
Makes backups first.
"""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")
MARK = "STUDY_TEACHER_PATCH"


def patch(path, edits):
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    bom = raw.startswith(b"\xef\xbb\xbf")
    t = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if MARK in t:
        print(path.name, "already patched"); return
    for a, b in edits:
        if t.count(a) != 1:
            raise SystemExit(f"{path.name}: could not find: {a[:70]!r}")
        t = t.replace(a, b)
    shutil.copy2(path, path.with_name(f"{path.stem}_before_study_teacher_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


# ---------------- pet: new "teaching" mood ----------------
patch(BASE / "interface" / "pet.html", [
    ("  working: { eyeOpen:1.1, glow:1.0,  bobAmp:0.12,  bobSpeed:3.2, fold:0.0,  flapAmp:0.5,  flapSpeed:11,  headPitch:-0.05,headTilt:0.0,  bodyY:0.08,  armSwing:0.18, tailSwing:0.4 }\n",
     "  working: { eyeOpen:1.1, glow:1.0,  bobAmp:0.12,  bobSpeed:3.2, fold:0.0,  flapAmp:0.5,  flapSpeed:11,  headPitch:-0.05,headTilt:0.0,  bodyY:0.08,  armSwing:0.18, tailSwing:0.4 },\n"
     "  /* STUDY_TEACHER_PATCH */\n"
     "  teaching:{ eyeOpen:1.1, glow:1.0,  bobAmp:0.05,  bobSpeed:2.0, fold:0.15, flapAmp:0.12, flapSpeed:3,   headPitch:0.0,  headTilt:0.0,  bodyY:0.02,  armSwing:0.5,  tailSwing:0.3 },\n"
     "  listening:{ eyeOpen:1.15,glow:0.9,  bobAmp:0.04,  bobSpeed:1.6, fold:0.2,  flapAmp:0.08, flapSpeed:2.4, headPitch:-0.04,headTilt:0.12, bodyY:0.0,   armSwing:0.08, tailSwing:0.2 }\n"),
    ("    st.yaw = spinAngle; st.headYaw = Math.sin(st.time*0.7)*0.15; st.lookPitch = 0; st.lean = 0; st.bank = 0;\n",
     "    st.yaw = spinAngle; st.headYaw = Math.sin(st.time*0.7)*0.15; st.lookPitch = 0; st.lean = 0; st.bank = 0;\n"
     "    if (mood === \"teaching\" || mood === \"listening\") {\n"
     "      // Teacher: look between the student and the board, nod while talking.\n"
     "      const tt = st.time;\n"
     "      const toBoard = mood === \"teaching\" ? (Math.sin(tt*0.45) > 0.2 ? -0.75 : -0.15) : -0.1;\n"
     "      st.yaw += (toBoard - st.yaw)*(1 - Math.exp(-dt*3));\n"
     "      st.headYaw = st.yaw*0.3 + Math.sin(tt*1.3)*0.08;\n"
     "      st.lookPitch = mood === \"teaching\" ? Math.sin(tt*7)*0.07 + Math.sin(tt*2.3)*0.04 : 0;\n"
     "      st.lean = mood === \"teaching\" ? 0.06 : 0;\n"
     "      spinAngle = st.yaw;\n"
     "    }\n"),
])

# ---------------- board: small window + teacher + summary ----------------
patch(BASE / "interface" / "study_board.js", [
    ('''#board{position:fixed;inset:0;z-index:200;display:none;flex-direction:column;background:
  radial-gradient(ellipse at 50% 0%,rgba(255,255,255,.05),transparent 60%),#0b0d0c;color:#f4f1e8;
  font:500 clamp(18px,1.45vw,26px)/1.5 "Kalam","Segoe Print","Comic Sans MS",cursive}
#board.on{display:flex}''',
     '''/* STUDY_TEACHER_PATCH: the board is a window, the teacher pet stands beside it */
#studyDim{position:fixed;inset:0;z-index:199;display:none;background:rgba(0,0,0,.55);backdrop-filter:blur(2px)}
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
  opacity:0;transform:translateY(8px);transition:opacity .3s,transform .3s;max-height:22vh;overflow:hidden}
#teacher .bubble.on{opacity:1;transform:none}
#teacher .bubble::after{content:"";position:absolute;left:30%;bottom:-14px;border:14px solid transparent;border-bottom:0;border-top-color:#f8f6ee}
#teacher .name{position:absolute;left:0;right:0;bottom:-4px;text-align:center;font:700 12px "Orbitron",sans-serif;letter-spacing:.2em;color:#ffd84d}
#board .sum{display:none;margin:12px 0 0;padding:14px 20px;border:2px solid #9fe8ff;border-radius:8px;background:rgba(159,232,255,.05)}
#board .sum.shown{display:block;animation:chalk .6s ease-out}
#board .sum h3{margin:0 0 6px;font:700 13px "Orbitron",sans-serif;letter-spacing:.16em;color:#9fe8ff}
#board .sum ul{margin:0;padding-left:1.2em}
#board .sum li{margin:3px 0}'''),
    ('''    const a = document.createElement("div"); a.className = "ans"; a.innerHTML = "<b>Answer:</b> " + clean(L.answer || ""); box.appendChild(a); math(a);
  }''',
     '''    const a = document.createElement("div"); a.className = "ans"; a.innerHTML = "<b>Answer:</b> " + clean(L.answer || ""); box.appendChild(a); math(a);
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
  }'''),
    ('''    const ans = box.querySelector(".ans"); if (ans) ans.classList.toggle("shown", status === "done");
    const cur = box.querySelector(".step.now") || (status === "done" ? ans : null);''',
     '''    const ans = box.querySelector(".ans"); if (ans) ans.classList.toggle("shown", status === "done");
    const sum = box.querySelector(".sum"); if (sum) sum.classList.toggle("shown", status === "done");
    const cur = box.querySelector(".step.now") || (status === "done" ? (sum || ans) : null);
    if (status === "done") teach("teaching", (lesson && lesson.summary_say) || "That's the lesson. Ask me your next question!");
    else teach("teaching", ((lesson && lesson.steps[step]) || {}).say || "");'''),
    ('''      if (!on) return;
      if (s.lesson_status === "thinking") {''',
     '''      if (!on) return;
      if (!s.lesson_status) teach("listening", "Ask me any question. I'll teach you on the board!");
      if (s.lesson_status === "thinking") {
        teach("teaching", "Hmm, let me think about that...");'''),
])

# ---------------- JARVIS: speak the summary at the end ----------------
patch(BASE / "jarvis_desktop_test.py", [
    ('''    bridge.lesson_status = "done"
    bridge.update_state(message=lesson["title"] + " - lesson complete. Ask your next question.",
                        status="SYSTEM ACTIVE // LISTENING")
''',
     '''    bridge.lesson_status = "done"  # STUDY_TEACHER_PATCH: answer + summary appear now
    bridge.update_state(message=lesson["title"] + " - lesson complete. Ask your next question.",
                        status="SYSTEM ACTIVE // LISTENING")
    if bridge.study and lesson.get("summary_say"):
        speak("To summarise. " + lesson["summary_say"], lesson["lang"])
'''),
])
