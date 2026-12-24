"""STUDY MODE: "study mode on" turns the dashboard into a black teaching board.
Every question is then taught step by step (spoken + written, maths, diagrams, 3D).
"study mode off" (or the CLOSE BOARD button) goes back to normal.
Makes backups first.
"""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")
MARK = "STUDY_MODE_PATCH"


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
    shutil.copy2(path, path.with_name(f"{path.stem}_before_study_mode_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


patch(BASE / "jarvis_bridge_part.py", [
    ('        self.guest = False  # GUEST_THEME_PATCH\n',
     '        self.guest = False  # GUEST_THEME_PATCH\n'
     '        # STUDY_MODE_PATCH\n'
     '        self.study = False\n        self.lesson = None\n        self.lesson_id = 0\n'
     '        self.lesson_step = 0\n        self.lesson_status = ""\n        self.lesson_question = ""\n'),
    ('''            "guest": bool(self.guest)
        }''',
     '''            "guest": bool(self.guest),
            "study": bool(self.study),
            "lesson": self.lesson,
            "lesson_id": self.lesson_id,
            "lesson_step": self.lesson_step,
            "lesson_status": self.lesson_status,
            "lesson_question": self.lesson_question
        }'''),
])

patch(BASE / "interface" / "index_native_test.html", [
    ('    setTheme(s.guest);\n',
     '    setTheme(s.guest);\n    if (window.StudyBoard) StudyBoard.update(s);  /* STUDY_MODE_PATCH */\n'),
    ('</body>', '<script src="study_board.js"></script>\n</body>'),
])

patch(BASE / "jarvis_desktop_test.py", [
    ("from jarvis_bridge_part import JarvisBridge\n",
     "from jarvis_bridge_part import JarvisBridge\nfrom study_mode import make_lesson, study_command  # STUDY_MODE_PATCH\n"),
    ("_LAST_REJECT = [0.0]\n",
     '''def set_study(bridge, on, heard=""):
    bridge.study = on
    bridge.lesson_status = ""
    log_error(f"DIAG: study mode set to {on}")
    if on:
        bridge.show_dashboard()
        msg = "Study mode on. Ask me any question, and I will teach you on the board."
    else:
        msg = "Study mode off."
    bridge.update_state(user=heard, message=msg, status="SYSTEM ACTIVE // LISTENING")
    speak(msg)


def run_lesson(client, bridge, question):
    """Teach one question on the black board, step by step."""
    bridge.show_dashboard()
    bridge.lesson_question = question
    bridge.lesson_status = "thinking"
    bridge.update_state(user=question, message="Preparing your lesson...",
                        status="SYSTEM ACTIVE // TEACHING")
    started = time.time()
    try:
        lesson = make_lesson(client, question)
    except Exception as error:
        log_error("DIAG: lesson failed: " + repr(error))
        bridge.lesson_status = "done" if bridge.lesson else ""
        speak("Sorry, I could not prepare the lesson. Please ask again.")
        return
    log_error(f"DIAG: lesson ready in {time.time() - started:.1f}s, {len(lesson['steps'])} steps")
    bridge.lesson = lesson
    bridge.lesson_id += 1
    bridge.lesson_step = 0
    bridge.lesson_status = "teaching"
    bridge.update_state(message=lesson["title"], status="SYSTEM ACTIVE // TEACHING")
    for i, step in enumerate(lesson["steps"]):
        if not bridge.study:
            break
        bridge.lesson_step = i
        if step["say"]:
            speak(step["say"], lesson["lang"])
    bridge.lesson_status = "done"
    bridge.update_state(message=lesson["title"] + " - lesson complete. Ask your next question.",
                        status="SYSTEM ACTIVE // LISTENING")


_LAST_REJECT = [0.0]
'''),
    ('''                _g = guest_command(lowered)
                if _g is not None:
                    apply_guest(bridge, _g, cleaned)
                    return
''',
     '''                _g = guest_command(lowered)
                if _g is not None:
                    apply_guest(bridge, _g, cleaned)
                    return
                _s = study_command(lowered)
                if _s is not None:
                    set_study(bridge, _s, cleaned)
                    return
'''),
    ('''                if lowered in {"stop jarvis", "exit jarvis", "quit jarvis"}:
                    speak("Goodbye.", "en-IN")
                    bridge.request_stop()
                    return
''',
     '''                if lowered in {"stop jarvis", "exit jarvis", "quit jarvis"}:
                    speak("Goodbye.", "en-IN")
                    bridge.request_stop()
                    return

                if bridge.study:
                    run_lesson(client, bridge, cleaned)
                    return
'''),
    ('''                    _g = guest_command(short)
                    if _g is not None:
                        apply_guest(bridge, _g, heard)
                        continue
''',
     '''                    _g = guest_command(short)
                    if _g is not None:
                        apply_guest(bridge, _g, heard)
                        continue

                    _s = study_command(short)
                    if _s is not None:
                        set_study(bridge, _s, heard)
                        continue
'''),
    ('''                        # Clear old wake audio so it does not reopen.
                        for _ in range(40):
                            wake.predict(np.zeros(1280, dtype=np.int16))
                        continue

                    history.append(''',
     '''                        # Clear old wake audio so it does not reopen.
                        for _ in range(40):
                            wake.predict(np.zeros(1280, dtype=np.int16))
                        continue

                    if bridge.study and heard:
                        run_lesson(client, bridge, heard)
                        continue

                    history.append('''),
])
