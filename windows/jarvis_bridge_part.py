import os
import queue
import subprocess
import threading
import webbrowser
import json
import time
from pathlib import Path
import jarvis_names as _NAMES      # NAMES_PATCH
import jarvis_connect as _CONNECT

def _load_d3():
    try:
        return bool(json.loads((Path(__file__).resolve().parent / "permissions.json").read_text(encoding="utf-8")).get("d3", True))
    except Exception:
        return True


def _automation_state():
    try:
        from automation import automation_state
        return automation_state()
    except Exception:
        return "ask"


PET_STATE_FILE = Path(__file__).resolve().parent / "pet_state.json"
PET_COMMAND_FILE = Path(__file__).resolve().parent / "pet_command.json"


def _pet_choice():
    try:
        return json.loads((Path(__file__).resolve().parent / "pet_choice.json").read_text(encoding="utf-8")).get("pet", "")
    except Exception:
        return ""


class JarvisBridge:

    def __init__(self, command_queue, stop_event):
        self._commands = command_queue
        self._stop_event = stop_event
        self._window = None

        self.last_user = ""
        self.last_message = _NAMES.say("JARVIS is ready.")
        self.status = "SYSTEM ACTIVE // LISTENING"
        self.dashboard_visible = False
        self.guest = False  # GUEST_THEME_PATCH
        self._hand = None      # HAND_MODE_PATCH (private: pywebview must not crawl it)
        self._viz = None       # VOICE_RING_PATCH: live mic level from the main program
        self.auth = "pending"  # OWNER_AUTH_PATCH: face / voice / pending / guest
        self._on_file = None
        self.need_key = False   # UPGRADES_V1_PATCH
        self.help_open = False
        self.alarm = ""          # ALARM_PATCH: text while an alarm is ringing
        self.perm_card = False   # AUTOMATION_PATCH
        self.d3 = _load_d3()      # VOICE_ONLY_MODES_PATCH
        self._on_alarm_stop = None
        # STUDY_MODE_PATCH
        self.study = False
        self.lesson = None
        self.lesson_id = 0
        self.lesson_step = 0
        self.lesson_status = ""
        self.lesson_question = ""
        self._write_pet_state()
        threading.Thread(
            target=self._watch_pet_commands,
            name="JARVIS-PetCommands",
            daemon=True
        ).start()

    def send_command(self, text):
        text = str(text or "").strip()

        if not text:
            return {"ok": False, "message": "Empty command"}

        if self._stop_event.is_set():
            return {"ok": False, "message": "JARVIS is stopping"}

        self.last_user = text
        self.status = "SYSTEM ACTIVE // PROCESSING"
        self._commands.put(text)

        return {"ok": True, "message": "Command received"}

    def get_state(self):
        return {
            "you": self.last_user,
            "jarvis": self.last_message,
            "status": self.status,
            "guest": bool(self.guest),
            "auth": "guest" if self.guest else str(getattr(self, "auth", "pending")),   # OWNER_AUTH_PATCH
            "study": bool(self.study),
            "lesson": self.lesson,
            "lesson_id": self.lesson_id,
            "lesson_step": self.lesson_step,
            "lesson_status": self.lesson_status,
            "lesson_question": self.lesson_question,
            "hand": bool(self._hand and self._hand.on),
            "need_key": bool(self.need_key),
            "help_open": bool(self.help_open),
            "alarm": self.alarm,
            "perm_card": bool(self.perm_card),
            "d3": bool(self.d3),
            "automation": _automation_state(),
            "names": _NAMES.both(),                      # NAMES_PATCH
            "connect": _CONNECT.state(),                 # only how long the code stays, never the code
            "pet": _pet_choice()                         # ROBOT_PETS_PATCH
        }

    def stop_alarm(self):
        if self._on_alarm_stop:
            threading.Thread(target=self._on_alarm_stop, daemon=True).start()
        return True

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

    # NAMES_PATCH: the settings box of the dashboard. The page of this program is the only one that can call these.
    def set_names(self, owner, assistant):
        if self.guest:
            return {"ok": False, "message": "Only my owner can change this."}
        ok, text = _NAMES.change(owner, assistant)
        return {"ok": ok, "message": text}

    def connect_show(self):
        ok, text = _CONNECT.show()
        return {"ok": ok, "message": text}

    def connect_code(self):
        return _CONNECT.code()

    def connect_hide(self):
        _CONNECT.hide()
        return True

    def get_level(self):
        """VOICE_RING_PATCH: microphone loudness (0..1) and whether JARVIS is speaking."""
        import time as _t
        v = self._viz or {}
        fresh = _t.time() - v.get("t", 0) < 0.5
        return {"mic": round(min(1.0, v.get("mic", 0) / 3000.0), 3) if fresh else 0.0,
                "speaking": bool(v.get("speaking"))}

    def get_stats(self):
        """POWER_PATCH: the real processor and memory load, the research that is running, and your city."""
        try:
            import jarvis_power as _P
            return dict(_P.stats(), city=_P._load().get("city"))
        except Exception:
            return {}

    def get_hand(self):
        h = self._hand
        if not (h and h.on):
            return {"on": False}
        from hand_mode import GESTURE_NAMES
        return {"on": True, "img": h.preview, "gesture": GESTURE_NAMES.get(h.gesture, h.gesture),
                "lesson": h.lesson_info}   # HAND_LESSON_PATCH

    def drop_file(self, name, mime, data):
        if self._on_file:
            threading.Thread(target=self._on_file, args=(str(name), str(mime), str(data)),
                             daemon=True).start()
        return True

    def update_state(self, user=None, message=None, status=None):
        if user is not None:
            self.last_user = _NAMES.shown(str(user))

        if message is not None:
            self.last_message = _NAMES.say(str(message))

        if status is not None:
            self.status = str(status)

        self._write_pet_state()

    def show_dashboard(self):
        if self._window:
            self._window.show()
            try:                                                    # BRING_FRONT_PATCH: in front of other windows
                import threading as _th, jarvis_front as _FR
                _th.Timer(0.2, _FR.front_title, ("JARVIS", True)).start()
            except Exception:
                pass
            self.dashboard_visible = True
            self._write_pet_state()
            return "Dashboard shown"

        return "Window not ready"

    def hide_dashboard(self):
        if self._window:
            self._window.hide()
            self.dashboard_visible = False
            self._write_pet_state()
            return "Dashboard hidden"

        return "Window not ready"

    def open_item(self, name):
        name = str(name or "").lower().strip()

        if name == "files":
            os.startfile("explorer")
        elif name == "browser":
            webbrowser.open("https://www.google.com")
        elif name == "terminal":
            subprocess.Popen(["cmd.exe"])
        elif name == "media":
            webbrowser.open("https://www.youtube.com")
        elif name == "network":
            os.startfile("ms-settings:network-status")
        else:
            return "This shortcut is not supported yet."

        return "Shortcut opened"

    def request_stop(self):
        self._stop_event.set()
        self.status = "SYSTEM STOPPING"
        self._write_pet_state()
        return "Stop requested"

    def _write_pet_state(self):
        try:
            data = {
                "status": self.status,
                "dashboard": getattr(self, "dashboard_visible", False),
                "message": self.last_message,            # ROBOT_PETS_PATCH: the robot's face follows this
                "study": bool(getattr(self, "study", False)),
                "time": time.time()
            }
            tmp = PET_STATE_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(data), encoding="utf-8")
            os.replace(tmp, PET_STATE_FILE)
        except Exception:
            pass

    def _watch_pet_commands(self):
        while not self._stop_event.is_set():
            try:
                if PET_COMMAND_FILE.exists():
                    data = json.loads(
                        PET_COMMAND_FILE.read_text(encoding="utf-8") or "{}"
                    )
                    PET_COMMAND_FILE.unlink()
                    if time.time() - float(data.get("time", 0)) < 15:
                        action = data.get("action")
                        if action == "show":
                            self.show_dashboard()
                        elif action == "stop":
                            self.request_stop()
            except Exception:
                pass
            time.sleep(0.4)
