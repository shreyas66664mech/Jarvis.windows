"""HAND MODE: "hand mode on" / "hand mode off" (voice or typed). Voice commands keep working.
Also: drop any image / PDF / text file on the dashboard -> JARVIS teaches it on the board.
Makes backups first.
"""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")
MARK = "HAND_MODE_PATCH"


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
    shutil.copy2(path, path.with_name(f"{path.stem}_before_hand_mode_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


patch(BASE / "jarvis_bridge_part.py", [
    ('''        self.guest = False  # GUEST_THEME_PATCH\n''',
     '''        self.guest = False  # GUEST_THEME_PATCH\n'''
     '''        self._hand = None      # HAND_MODE_PATCH (private: pywebview must not crawl it)\n'''
     '''        self._on_file = None\n'''),
    ('''            "lesson_question": self.lesson_question
        }
''',
     '''            "lesson_question": self.lesson_question,
            "hand": bool(self._hand and self._hand.on)
        }

    def get_hand(self):
        h = self._hand
        if not (h and h.on):
            return {"on": False}
        from hand_mode import GESTURE_NAMES
        return {"on": True, "img": h.preview, "gesture": GESTURE_NAMES.get(h.gesture, h.gesture)}

    def drop_file(self, name, mime, data):
        if self._on_file:
            threading.Thread(target=self._on_file, args=(str(name), str(mime), str(data)),
                             daemon=True).start()
        return True
'''),
])

patch(BASE / "study_mode.py", [
    ('def make_lesson(client, question, log=print):\n',
     'def make_lesson(client, question, log=print, file=None):  # HAND_MODE_PATCH: file=(mime, bytes)\n'),
    ('''                r = client.models.generate_content(model=model, contents=[question],''',
     '''                contents = [question]
                if file:
                    contents = [types.Part.from_bytes(data=file[1], mime_type=file[0]),
                                "Teach me what is in this file, as a teacher. If it contains questions "
                                "or problems, solve them step by step."]
                r = client.models.generate_content(model=model, contents=contents,'''),
])

patch(BASE / "interface" / "index_native_test.html", [
    ('<script src="study_board.js"></script>\n',
     '<script src="study_board.js"></script>\n<script src="hand_ui.js"></script><!-- HAND_MODE_PATCH -->\n'),
])

patch(BASE / "interface" / "study_board.js", [
    ('''    const box = document.getElementById("bSteps"); box.innerHTML = "";\n''',
     '''    const box = document.getElementById("bSteps"); box.innerHTML = "";
    /* HAND_MODE_PATCH: show a dropped picture at the top of the board */
    const di = window._droppedImg;
    if (di && (L.question || "").includes(di.name)) {
      const im = document.createElement("img"); im.src = di.url;
      im.style.cssText = "display:block;max-width:100%;max-height:38vh;margin:0 0 16px;border-radius:6px;border:1px solid rgba(255,255,255,.2)";
      box.appendChild(im);
    }
'''),
])

patch(BASE / "jarvis_desktop_test.py", [
    ("from study_mode import make_lesson, study_command  # STUDY_MODE_PATCH\n",
     "from study_mode import make_lesson, study_command  # STUDY_MODE_PATCH\n"
     "from hand_mode import HandMode  # HAND_MODE_PATCH\n"),
    # ---- hand mode helpers ----
    ("_LESSON = {\"token\": 0, \"thread\": None}\n",
     '''HAND = HandMode(log=log_error)


def hand_command(text):
    """True = hand mode on, False = off, None = not a hand-mode command."""
    t = " " + str(text or "").lower().strip(" .!?") + " "
    if not re.search(r"\\b(hand|hands|and)\\s+(mode|gestures?|control)\\b", t):
        return None
    if re.search(r"\\b(off|of|stop|disable|close|exit|end|band)\\b", t):
        return False
    return True


def set_hand(bridge, on, heard=""):
    if on:
        bridge.update_state(user=heard, message="Starting the camera...", status="SYSTEM ACTIVE // PROCESSING")
        ok = HAND.start()
        msg = ("Hand mode on. Point your finger to move the cursor, pinch to click. "
               "Open palm shows me, fist hides me.") if ok else \\
              "Sorry, I could not open the camera. Close other apps using it and try again."
    else:
        HAND.stop()
        msg = "Hand mode off."
    log_error(f"DIAG: hand mode set to {on}")
    bridge.update_state(user=heard, message=msg, status="SYSTEM ACTIVE // LISTENING")
    speak(msg)


def hand_screenshot():
    # Windows + Print Screen: saves to Pictures\\Screenshots
    k = ctypes.windll.user32.keybd_event
    k(0x5B, 0, 0, 0); k(0x2C, 0, 0, 0); k(0x2C, 0, 2, 0); k(0x5B, 0, 2, 0)
    speak("Screenshot saved.")


FILE_TYPES = ("image/", "application/pdf", "text/")


def file_lesson(client, bridge, name, mime, data):
    import base64 as _b64
    mime = mime or ("application/pdf" if name.lower().endswith(".pdf") else
                    "text/plain" if name.lower().endswith((".txt", ".md", ".py", ".csv")) else "")
    if not mime.startswith(FILE_TYPES):
        speak("I can teach from pictures, PDF files and text files.")
        return
    try:
        raw = _b64.b64decode(data)
    except Exception:
        speak("Sorry, I could not read that file.")
        return
    log_error(f"DIAG: file dropped: {name} ({mime}, {len(raw)} bytes)")
    if not bridge.study:
        bridge.study = True
        bridge.show_dashboard()
    start_lesson(client, bridge, "File: " + name, file=(mime, raw))


_LESSON = {"token": 0, "thread": None}
'''),
    ('''def start_lesson(client, bridge, question):
    stop_lesson()
    token = _LESSON["token"]
    t = threading.Thread(target=run_lesson, args=(client, bridge, question, token), daemon=True)''',
     '''def start_lesson(client, bridge, question, file=None):
    stop_lesson()
    token = _LESSON["token"]
    t = threading.Thread(target=run_lesson, args=(client, bridge, question, token, file), daemon=True)'''),
    ('def run_lesson(client, bridge, question, token=None):\n',
     'def run_lesson(client, bridge, question, token=None, file=None):\n'),
    ('        lesson = make_lesson(client, question)\n',
     '        lesson = make_lesson(client, question, file=file)\n'),
    # ---- thumbs up / down answers yes-no ----
    ('''    speak(question, lang, english)
    audio = listen(noise)
    if not owner_ok():''',
     '''    speak(question, lang, english)
    _asked = time.time()
    audio = listen(noise)
    _g = HAND.take_answer(_asked) if HAND.on else None
    if _g is not None:
        log_error(f"DIAG: yes/no from hand gesture -> {_g}")
        return _g
    if not owner_ok():'''),
    ('''            if (started and quiet > 12) or (
                not started and i > 87
            ):
                break
''',
     '''            if (started and quiet > 12) or (
                not started and i > 87
            ):
                break
            if HAND.on and HAND.answer and HAND.answer[1] > time.time() - 2:
                break   # thumbs up / down given
'''),
    # ---- wire callbacks when the worker starts ----
    ('''            client = genai.Client(api_key=api_key())
            CLIENT = client
''',
     '''            client = genai.Client(api_key=api_key())
            CLIENT = client
            bridge._hand = HAND
            HAND.on_show = bridge.show_dashboard
            HAND.on_hide = bridge.hide_dashboard
            HAND.on_screenshot = hand_screenshot
            bridge._on_file = lambda n, m, d: file_lesson(client, bridge, n, m, d)
'''),
    # ---- voice + typed commands ----
    ('''                _s = study_command(lowered)
                if _s is not None:
                    set_study(bridge, _s, cleaned)
                    return
''',
     '''                _s = study_command(lowered)
                if _s is not None:
                    set_study(bridge, _s, cleaned)
                    return
                _h = hand_command(lowered)
                if _h is not None:
                    set_hand(bridge, _h, cleaned)
                    return
'''),
    ('''                    _s = study_command(short)
                    if _s is not None:
                        set_study(bridge, _s, heard)
                        continue
''',
     '''                    _s = study_command(short)
                    if _s is not None:
                        set_study(bridge, _s, heard)
                        continue

                    _h = hand_command(short)
                    if _h is not None:
                        set_hand(bridge, _h, heard)
                        continue
'''),
])
