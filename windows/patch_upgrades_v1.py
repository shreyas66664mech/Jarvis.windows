"""JARVIS UPGRADES v1: reminders & timers, memory notes, open any app, PC controls,
help screen, first-time key setup. Makes backups first."""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")
MARK = "UPGRADES_V1_PATCH"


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
    shutil.copy2(path, path.with_name(f"{path.stem}_before_upgrades_v1_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


patch(BASE / "jarvis_bridge_part.py", [
    ('''        self._on_file = None\n''',
     '''        self._on_file = None\n'''
     '''        self.need_key = False   # UPGRADES_V1_PATCH\n'''
     '''        self.help_open = False\n'''),
    ('''            "hand": bool(self._hand and self._hand.on)
        }
''',
     '''            "hand": bool(self._hand and self._hand.on),
            "need_key": bool(self.need_key),
            "help_open": bool(self.help_open)
        }

    def close_help(self):
        self.help_open = False
        return True

    def set_key(self, key):
        key = str(key or "").strip()
        if not (key.startswith("AIza") and len(key) >= 30) or any(c.isspace() for c in key):
            return {"ok": False, "message": "That does not look like a Gemini key (it starts with AIza)."}
        (Path(__file__).resolve().parent / "key.txt").write_text(key, encoding="utf-8")
        self.need_key = False
        return {"ok": True, "message": "Saved. Starting JARVIS..."}
'''),
])

patch(BASE / "interface" / "index_native_test.html", [
    ('<script src="hand_ui.js"></script><!-- HAND_MODE_PATCH -->\n',
     '<script src="hand_ui.js"></script><!-- HAND_MODE_PATCH -->\n<script src="extras_ui.js"></script><!-- UPGRADES_V1_PATCH -->\n'),
    ('    if (window.StudyBoard) StudyBoard.update(s);  /* STUDY_MODE_PATCH */\n',
     '    if (window.StudyBoard) StudyBoard.update(s);  /* STUDY_MODE_PATCH */\n'
     '    if (window.ExtrasUI) ExtrasUI.update(s);\n'),
])

PROMPT_ADD = '''reminder:
Set a reminder or a timer.
target = what to remind about, short (for a plain timer use "timer").
message = WHEN, in one of these forms only: seconds from now as digits ("in 10 minutes" -> "600",
"timer for 5 minutes" -> "300"), or a clock time "HH:MM" in 24-hour form ("at 6 pm" -> "18:00"),
or "YYYY-MM-DD HH:MM" for another day.
reply = short confirmation like "Okay, I will remind you in 10 minutes."

reminders:
List the upcoming reminders (target "list") or cancel all of them (target "cancel").
reply = "" (JARVIS reads them itself).

note:
Remember something the owner tells you ("remember that ...", "note that ...").
target = the fact, written clearly in English. To delete all notes, target = "forget everything".
reply = short confirmation. Questions about saved notes are action answer (use SAVED NOTES below).

system:
Control the computer.
target = lock, battery, screenshot, brightness_up, brightness_down, shutdown, restart or cancel_shutdown.
reply = "" for battery, shutdown and restart.

help:
Show everything JARVIS can do ("help", "what can you do", "show commands").

'''

patch(BASE / "jarvis_desktop_test.py", [
    ("from hand_mode import HandMode  # HAND_MODE_PATCH\n",
     "from hand_mode import HandMode  # HAND_MODE_PATCH\n"
     "from jarvis_extras import (add_reminder, list_reminders, clear_reminders, describe_due,  # UPGRADES_V1_PATCH\n"
     "                           start_reminder_thread, add_note, notes_text, forget_notes, open_any_app,\n"
     "                           battery_text, lock_pc, change_brightness, power_off)\n"),
    # ---- prompt ----
    ('''app:
Open an application.
target = one of APPS_LIST.''',
     '''app:
Open an application.
target = one of APPS_LIST, or the name of any other installed app (for example "spotify", "vs code").'''),
    ('''stop:
Stop JARVIS.
''', PROMPT_ADD + '''stop:
Stop JARVIS.
'''),
    ('''8. JARVIS only prepares the message; the user manually presses Send.''',
     '''8. JARVIS asks the user to confirm, then sends the message itself.'''),
    # ---- saved notes go to Gemini (owner only) ----
    ('''                    f"Time now: {now}\\n"
                    "Recent talk:\\n"''',
     '''                    f"Time now: {now}\\n"
                    + ("" if bridge.guest else
                       "SAVED NOTES (things the owner asked you to remember):\\n" + (notes_text() or "none") + "\\n")
                    + "Recent talk:\\n"'''),
    # ---- helpers ----
    ("HAND = HandMode(log=log_error)\n",
     '''HAND = HandMode(log=log_error)
_BRIDGE = [None]   # UPGRADES_V1_PATCH


def reminder_due(r):
    b = _BRIDGE[0]
    text = "Your timer is done." if r.get("kind") == "timer" else "Reminder: " + r.get("text", "")
    log_error("DIAG: reminder due: " + text)
    if b:
        b.show_dashboard()
        b.update_state(message="⏰ " + text, status="SYSTEM ACTIVE // REMINDER")
    for _ in range(3):
        winsound.Beep(1250, 160)
        time.sleep(0.07)
    speak(text)
'''),
    # ---- new actions (after the reply was spoken) ----
    ('''    elif action == "control" and target in KEYS:

        press(
            KEYS[target],
            5 if target.startswith("volume") else 1
        )
''',
     '''    elif action == "control" and target in KEYS:

        press(
            KEYS[target],
            5 if target.startswith("volume") else 1
        )

    # ---------------- UPGRADES_V1 ----------------
    elif action == "app" and target:
        found = open_any_app(target)
        log_error(f"DIAG: open any app {target!r} -> {found!r}")
        if not found:
            speak(f"Sorry, I could not find an app called {target} on this computer.")

    elif action == "reminder":
        kind = "timer" if target.lower() in ("", "timer", "a timer") else "reminder"
        due = add_reminder(target, cmd.get("message"), kind)
        log_error(f"DIAG: reminder {target!r} when={cmd.get('message')!r} -> {due}")
        if due is None:
            speak("Sorry, I did not understand when. Say for example, remind me in 10 minutes.")
        elif not reply:
            speak(f"Okay, {'timer set' if kind == 'timer' else 'I will remind you'} {describe_due(due)}.")

    elif action == "reminders":
        if "cancel" in target.lower() or "clear" in target.lower() or "delete" in target.lower():
            clear_reminders()
            speak("All reminders are cancelled.")
        else:
            items = list_reminders()
            if not items:
                speak("You have no reminders.")
            else:
                speak(f"You have {len(items)} reminder{'s' if len(items) > 1 else ''}. " + " ".join(
                    ("A timer" if r['kind'] == 'timer' else r['text']) + " " + describe_due(r['due']) + "."
                    for r in items[:5]))

    elif action == "note":
        if "forget everything" in target.lower() or target.lower() in ("forget", "delete all notes", "clear notes"):
            forget_notes()
            if not reply:
                speak("Done. I forgot all your notes.")
        elif add_note(target) and not reply:
            speak("Okay, I will remember that.")

    elif action == "system":
        t = target.lower()
        if t == "battery":
            speak(battery_text())
        elif t == "lock":
            lock_pc()
        elif t == "screenshot":
            hand_screenshot()
        elif t in ("brightness_up", "brightness_down"):
            v = change_brightness(20 if t == "brightness_up" else -20)
            speak(f"Brightness {v} percent." if v is not None else "Sorry, I cannot change the brightness on this screen.")
        elif t in ("shutdown", "restart"):
            word = "shut down" if t == "shutdown" else "restart"
            if ask_yes_no(client, f"Are you sure you want to {word} the computer?", noise=noise):
                power_off(restart=(t == "restart"))
                speak(f"Okay. The computer will {word} in 15 seconds. Say cancel shutdown to stop it.")
            else:
                speak("Okay, cancelled.")
        elif t == "cancel_shutdown":
            subprocess.Popen(["shutdown", "/a"], creationflags=0x08000000)
            speak("Shutdown cancelled.")

    elif action == "help":
        if _BRIDGE[0]:
            _BRIDGE[0].show_dashboard()
            _BRIDGE[0].help_open = True
'''),
    # ---- worker start: first-time key, reminders thread ----
    ('''            client = genai.Client(api_key=api_key())
            CLIENT = client
''',
     '''            _BRIDGE[0] = bridge  # UPGRADES_V1_PATCH
            _kf = BASE / "key.txt"
            if not _kf.exists() or not _kf.read_text(encoding="utf-8", errors="ignore").strip():
                bridge.need_key = True
                bridge.show_dashboard()
                speak("Welcome. I am JARVIS. Please type your Gemini key on the screen to start.")
                while bridge.need_key and not stop_event.is_set():
                    time.sleep(0.5)
            client = genai.Client(api_key=api_key())
            CLIENT = client
            start_reminder_thread(reminder_due, log=log_error)
'''),
])
