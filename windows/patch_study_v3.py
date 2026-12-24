"""STUDY MODE v3:
 - the dashboard turns GREEN while study mode is on
 - lessons run in the background, so the mic keeps listening:
   "study mode off" stops the lesson instantly (even mid-sentence),
   "stop" / "stop teaching" stops only the current lesson,
   a new question replaces the current lesson.
 - while a lesson is speaking, JARVIS ignores everything else it hears
   (so it does not answer its own voice).
Makes backups first.
"""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")
MARK = "STUDY_V3_PATCH"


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
    shutil.copy2(path, path.with_name(f"{path.stem}_before_study_v3_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


patch(BASE / "interface" / "index_native_test.html", [
    ("  --deep1:10,45,150; --deep2:10,35,125; --deep3:8,18,52}\n",
     "  --deep1:10,45,150; --deep2:10,35,125; --deep3:8,18,52}\n"
     "/* STUDY_V3_PATCH: green = study mode */\n"
     "html.study{--red:#22e07a; --red2:#0f8a45; --red3:#5dff9f; --rgb:34,224,122; --redglow:rgba(34,224,122,.45);\n"
     "  --deep1:12,110,55; --deep2:10,85,45; --deep3:6,34,20}\n"),
    ('function setTheme(guest){ document.documentElement.classList.toggle("guest",!!guest);\n'
     '  Object.assign(THEME, guest?{rgb:"47,123,255",hex:"#2f7bff",hex2:"#5a9bff"}:{rgb:"255,45,61",hex:"#ff2d3d",hex2:"#ff4b57"}); }',
     'function setTheme(guest,study){ document.documentElement.classList.toggle("guest",!!guest && !study);\n'
     '  document.documentElement.classList.toggle("study",!!study);\n'
     '  Object.assign(THEME, study?{rgb:"34,224,122",hex:"#22e07a",hex2:"#5dff9f"}:guest?{rgb:"47,123,255",hex:"#2f7bff",hex2:"#5a9bff"}:{rgb:"255,45,61",hex:"#ff2d3d",hex2:"#ff4b57"}); }'),
    ("    setTheme(s.guest);\n", "    setTheme(s.guest, s.study);\n"),
])

patch(BASE / "jarvis_desktop_test.py", [
    # cancellable Windows speech
    ("                _SPEAKER.lines.get(timeout=limit)\n                return\n",
     "                _end = time.time() + limit  # STUDY_V3_PATCH: can be cut off\n"
     "                while True:\n"
     "                    if _SPEECH_CANCEL.is_set():\n"
     "                        _SPEAKER.kill(); _SPEAKER = None\n"
     "                        return\n"
     "                    try:\n"
     "                        _SPEAKER.lines.get(timeout=0.1)\n"
     "                        return\n"
     "                    except queue.Empty:\n"
     "                        if time.time() > _end:\n"
     "                            raise\n"),
    ("def _speaker_reader(proc, lines):\n",
     "_SPEECH_CANCEL = threading.Event()\n\n\ndef _speaker_reader(proc, lines):\n"),
    # study on/off + background lessons
    ('''def set_study(bridge, on, heard=""):
    bridge.study = on
    bridge.lesson_status = ""
''',
     '''_LESSON = {"token": 0, "thread": None}


def lesson_running():
    t = _LESSON["thread"]
    return bool(t and t.is_alive())


def stop_lesson():
    """Cut the current lesson off immediately (also mid-sentence)."""
    _LESSON["token"] += 1
    if lesson_running():
        _SPEECH_CANCEL.set()
        _LESSON["thread"].join(timeout=3)
        _SPEECH_CANCEL.clear()


def start_lesson(client, bridge, question):
    stop_lesson()
    token = _LESSON["token"]
    t = threading.Thread(target=run_lesson, args=(client, bridge, question, token), daemon=True)
    _LESSON["thread"] = t
    t.start()


def set_study(bridge, on, heard=""):
    stop_lesson()
    bridge.study = on
    bridge.lesson_status = ""
'''),
    ('def run_lesson(client, bridge, question):\n',
     'def run_lesson(client, bridge, question, token=None):\n'
     '    live = lambda: bridge.study and (token is None or token == _LESSON["token"])\n'),
    ('''        log_error("DIAG: lesson failed: " + repr(error))
        bridge.lesson_status = "done" if bridge.lesson else ""
        speak("Sorry, I could not prepare the lesson. Please ask again.")
        return
''',
     '''        log_error("DIAG: lesson failed: " + repr(error))
        if live():
            bridge.lesson_status = "done" if bridge.lesson else ""
            speak("Sorry, I could not prepare the lesson. Please ask again.")
        return
    if not live():
        return
'''),
    ('''    for i, step in enumerate(lesson["steps"]):
        if not bridge.study:
            break
''',
     '''    for i, step in enumerate(lesson["steps"]):
        if not live():
            return
'''),
    ('''    bridge.lesson_status = "done"  # STUDY_TEACHER_PATCH: answer + summary appear now''',
     '''    if not live():
        return
    bridge.lesson_status = "done"  # STUDY_TEACHER_PATCH: answer + summary appear now'''),
    ('''    if bridge.study and lesson.get("summary_say"):''',
     '''    if live() and lesson.get("summary_say"):'''),
    # typed question -> background lesson
    ('''                if bridge.study:
                    run_lesson(client, bridge, cleaned)
                    return
''',
     '''                if bridge.study:
                    if lowered in {"stop", "stop teaching", "stop the lesson"}:
                        stop_lesson(); bridge.lesson_status = "done" if bridge.lesson else ""
                        return
                    start_lesson(client, bridge, cleaned)
                    return
'''),
    # voice: while a lesson is speaking, only listen for stop words
    ('''                    if not owner_ok():
                        log_error("DIAG: ignored a voice that is not the owner's")''',
     '''                    if bridge.study and lesson_running():
                        _t = LOCAL_STT.get("text", "").lower().strip()
                        _t = re.sub(r"^(hey )?jarvis ", "", _t)
                        if _t:
                            log_error("DIAG: heard during lesson: " + _t)
                        if study_command(_t) is False:
                            set_study(bridge, False, _t)
                        elif re.search(r"\\b(stop|enough|quiet|shut up)\\b", _t):
                            stop_lesson()
                            bridge.lesson_status = "done" if bridge.lesson else ""
                            bridge.update_state(message="Lesson stopped. Ask your next question.",
                                                status="SYSTEM ACTIVE // LISTENING")
                        continue

                    if not owner_ok():
                        log_error("DIAG: ignored a voice that is not the owner's")'''),
    ('''                    if bridge.study and heard:
                        run_lesson(client, bridge, heard)
                        continue
''',
     '''                    if bridge.study and heard:
                        start_lesson(client, bridge, heard)
                        continue
'''),
])
