"""MODES BY OWNER VOICE ONLY:
 - remove the 3D button and the CLOSE BOARD button (no clicking modes on/off)
 - 3D view now switches by voice: "3D mode on" / "3D mode off" (or "flat mode")
 - typed commands in the console can NOT change modes or automation permission
   (only your voice, which is checked by the owner voice lock)
 - workflows (made by your voice) may still switch modes
 - cache-busting so the dashboard always loads the newest files
Makes backups first."""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")
MARK = "VOICE_ONLY_MODES_PATCH"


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
    shutil.copy2(path, path.with_name(f"{path.stem}_before_voice_only_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


V = STAMP
patch(BASE / "interface" / "index_native_test.html", [
    ('<script src="study_board.js"></script>', f'<script src="study_board.js?v={V}"></script><!-- {MARK} -->'),
    ('<script src="hand_ui.js"></script>', f'<script src="hand_ui.js?v={V}"></script>'),
    ('<script src="extras_ui.js"></script>', f'<script src="extras_ui.js?v={V}"></script>'),
    ('<script src="dash3d.js"></script>', f'<script src="dash3d.js?v={V}"></script>'),
    ('<script src="modes_ui.js"></script>', f'<script src="modes_ui.js?v={V}"></script>'),
    ("    if (window.ModesUI) ModesUI.update(s);\n",
     "    if (window.Dash3D) Dash3D.update(s);\n    if (window.ModesUI) ModesUI.update(s);\n"),
])

patch(BASE / "interface" / "study_board.js", [
    ('''  document.getElementById("bClose").onclick = () => {''',
     '''  document.getElementById("bClose").style.display = "none";  /* VOICE_ONLY_MODES_PATCH: say "study mode off" */
  if (0) document.getElementById("bClose").onclick = () => {'''),
])

patch(BASE / "interface" / "dash3d.js", [
    ('''  const btn = document.createElement("button"); btn.id = "d3btn"; document.body.appendChild(btn);
  const setOn = on => { document.documentElement.classList.toggle("d3", on); btn.textContent = on ? "3D ✔" : "3D ✖";
    try { localStorage.setItem("jarvis3d", on ? "1" : "0"); } catch (e) {} if (!on) app.style.transform = ""; };
  let on3d = true; try { on3d = localStorage.getItem("jarvis3d") !== "0"; } catch (e) {}
  setOn(on3d);
  btn.onclick = () => { on3d = !on3d; setOn(on3d); };''',
     '''  /* VOICE_ONLY_MODES_PATCH: no button - "3D mode on / off" by voice; the state comes from JARVIS */
  const setOn = on => { document.documentElement.classList.toggle("d3", on); if (!on) app.style.transform = ""; };
  let on3d = true;
  setOn(on3d);
  window.Dash3D = { update(s) { if (typeof s.d3 === "boolean" && s.d3 !== on3d) { on3d = s.d3; setOn(on3d); } } };'''),
])

patch(BASE / "interface" / "modes_ui.js", [
    ('''hint: "3D button, bottom-left"''', '''hint: 'Say "3D mode on / off"' /* VOICE_ONLY_MODES_PATCH */'''),
])

patch(BASE / "jarvis_bridge_part.py", [
    ('''        self.perm_card = False   # AUTOMATION_PATCH\n''',
     '''        self.perm_card = False   # AUTOMATION_PATCH\n'''
     '''        self.d3 = _load_d3()      # VOICE_ONLY_MODES_PATCH\n'''),
    ('''            "perm_card": bool(self.perm_card),''',
     '''            "perm_card": bool(self.perm_card),
            "d3": bool(self.d3),'''),
    ('''def _automation_state():''',
     '''def _load_d3():
    try:
        return bool(json.loads((Path(__file__).resolve().parent / "permissions.json").read_text(encoding="utf-8")).get("d3", True))
    except Exception:
        return True


def _automation_state():'''),
])

patch(BASE / "jarvis_desktop_test.py", [
    ('''def hand_command(text):''',
     '''def d3_command(text):
    """True = 3D view on, False = flat, None = not a 3D command.  VOICE_ONLY_MODES_PATCH"""
    t = " " + str(text or "").lower().strip(" .!?") + " "
    if re.search(r"\\bflat\\s+(mode|view|dashboard|screen)\\b", t):
        return False
    if not re.search(r"\\b(3d|3 d|three d|three-d)\\s*(mode|view|dashboard|screen)?\\b", t) or "model" in t:
        return None
    return not re.search(r"\\b(off|of|stop|disable|close|exit|end|flat)\\b", t)


def set_d3(bridge, on, heard=""):
    bridge.d3 = on
    try:
        p = json.loads((BASE / "permissions.json").read_text(encoding="utf-8"))
    except Exception:
        p = {}
    p["d3"] = on
    (BASE / "permissions.json").write_text(json.dumps(p, indent=2), encoding="utf-8")
    msg = "3D view on." if on else "Flat view on."
    bridge.update_state(user=heard, message=msg, status="SYSTEM ACTIVE // LISTENING")
    speak(msg)


MODE_WORDS = re.compile(r"\\b(allow|block|enable|disable|give)\\b.*\\b(automation|full control|computer control)\\b", re.I)


def hand_command(text):'''),
    # typed commands: no mode changes (workflows are trusted: they start with \\x01)
    ('''            def process_typed(text):
                cleaned = str(text or "").strip()
                if not cleaned:
                    return
''',
     '''            def process_typed(text):
                cleaned = str(text or "")
                trusted = cleaned.startswith("\\x01")      # sent by one of the owner's workflows
                cleaned = cleaned.lstrip("\\x01").strip()
                if not cleaned:
                    return
                _low = cleaned.casefold().strip(" .!?")
                if not trusted and (guest_command(_low) is not None or study_command(_low) is not None
                                    or hand_command(_low) is not None or d3_command(_low) is not None
                                    or MODE_WORDS.search(_low)):
                    log_error("DIAG: typed mode change refused: " + cleaned)
                    bridge.update_state(user=cleaned, message="Modes can only be changed by my owner's voice.",
                                        status="SYSTEM ACTIVE // LISTENING")
                    speak("Sorry. Modes can only be changed by my owner's voice.")
                    return
'''),
    ('''                            b.send_command(s)''',
     '''                            b._commands.put("\\x01" + s)   # trusted: the owner's own workflow'''),
    # voice: 3D on / off
    ('''                    _h = hand_command(short)
                    if _h is not None:
                        set_hand(bridge, _h, heard)
                        continue
''',
     '''                    _h = hand_command(short)
                    if _h is not None:
                        set_hand(bridge, _h, heard)
                        continue

                    _d = d3_command(short)
                    if _d is not None:
                        set_d3(bridge, _d, heard)
                        continue
'''),
])
