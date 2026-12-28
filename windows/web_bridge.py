"""JARVIS WEBSITE BRIDGE — lets the browser JARVIS (shreyas66664mech.github.io/Jarvis.windows)
control THIS computer when you say "automation mode on".

Safety:
- listens only on 127.0.0.1 (this computer), never on the network or the internet
- accepts commands only from the JARVIS website (checked by the browser's Origin header)
- the first time, Windows asks you "Allow JARVIS to control this computer?" (same list as the main JARVIS)
- only a fixed list of actions: open apps, Windows settings, media/volume, organise folders, your own
  scripts folder, battery/health, lock, screenshot, brightness. No shutdown, no deleting files.
Run:  python web_bridge.py   (keep the window open while you use the website)"""
import ctypes
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import automation as AUTO                                        # noqa: E402
from jarvis_extras import open_any_app, battery_text, lock_pc, change_brightness   # noqa: E402

PORT = 8770
VERSION = 2
ALLOWED = {"https://shreyas66664mech.github.io",
           "http://localhost:8766", "http://127.0.0.1:8766", "http://localhost:8765", "http://127.0.0.1:8765"}
if not AUTO.PYTHON.exists():                                     # running outside the pen drive
    AUTO.PYTHON = Path(sys.executable)
LOG = AUTO.LOGS / "web_bridge.log"


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {msg}"
    print(line, flush=True)
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def ask_permission():
    """Windows Yes/No box, on top of everything. Remembered per computer in permissions.json."""
    r = ctypes.windll.user32.MessageBoxW(
        None, f"The JARVIS website wants to control this computer ({AUTO.pc_name()}):\n"
              "open apps, settings, volume, organise folders, run your scripts.\n\nAllow it?",
        "J.A.R.V.I.S. — allow automation?", 0x04 | 0x20 | 0x40000 | 0x1000)   # Yes/No, question, topmost, system modal
    ok = r == 6
    AUTO.set_automation(ok)
    log(f"permission for {AUTO.pc_name()}: {'ALLOWED' if ok else 'BLOCKED'}")
    return ok


def health():
    try:
        import proactive as PRO
        return PRO.health_text()
    except Exception:
        class MS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in
                        ("tp", "ap", "tf", "af", "tv", "av", "ae")]
        m = MS(); m.l = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return f"Memory is at {m.load} percent. " + battery_text()


def screenshot():
    k = ctypes.windll.user32.keybd_event
    k(0x5B, 0, 0, 0); k(0x2C, 0, 0, 0); k(0x2C, 0, 2, 0); k(0x5B, 0, 2, 0)


def do(action, target):
    a, t = str(action or "").lower().strip(), str(target or "").strip()
    tl = t.lower()
    if a == "app":
        name = open_any_app(t)
        return (True, f"Opening {name}.") if name else (False, f"I could not find an app called {t} on this computer.")
    if a == "settings":
        if tl in ("dark_mode", "light_mode"):
            AUTO.set_dark_mode(tl == "dark_mode")
            return True, "Dark mode on." if tl == "dark_mode" else "Light mode on."
        return (True, f"Opening {t.replace('_', ' ') or 'settings'} settings.") if AUTO.open_settings(t) else (False, "I don't know that settings page.")
    if a == "media":
        if tl.startswith("volume:"):
            try:
                return True, f"Volume {AUTO.set_volume(int(float(tl.split(':', 1)[1])))} percent."
            except ValueError:
                return False, "Tell me the volume as a number."
        vk = AUTO.MEDIA_KEYS.get(tl)
        if not vk:
            return False, "I don't know that media control."
        AUTO.press_key(vk, 5 if tl.startswith("volume") else 1)
        return True, "Done."
    if a == "organize":
        if tl in ("undo", "undo organize", "undo organise"):
            n = AUTO.undo_organize()
            return True, f"Put back {n} files." if n else "There is nothing to undo."
        folder = AUTO.known_folder(t or "downloads")
        if not folder or not folder.is_dir():
            return False, "I could not find that folder."
        n, counts = AUTO.organize(folder)
        if not n:
            return True, f"{folder.name} is already tidy."
        return True, f"Organised {n} files in {folder.name}: " + ", ".join(f"{v} {k}" for k, v in counts.items()) + ". Say undo organise to put them back."
    if a == "script":
        if tl in ("", "list"):
            names = AUTO.list_scripts()
            return True, ("Your scripts: " + ", ".join(names)) if names else "Your scripts folder is empty."
        p = AUTO.find_script(t)
        if not p:
            return False, f"I could not find a script called {t}."
        code, out = AUTO.run_file(p)
        tail = out.strip().splitlines()[-1][:160] if out.strip() else ""
        return code == 0, (f"{p.stem} finished." if code == 0 else f"{p.stem} failed.") + (f" It said: {tail}" if tail else "")
    if a == "system":
        if tl == "health":
            return True, health()
        if tl == "battery":
            return True, battery_text()
        if tl == "lock":
            lock_pc()
            return True, "Locking the computer."
        if tl == "screenshot":
            screenshot()
            return True, "Screenshot saved in Pictures, Screenshots."
        if tl in ("brightness_up", "brightness_down"):
            v = change_brightness(20 if tl == "brightness_up" else -20)
            return (True, f"Brightness {v} percent.") if v is not None else (False, "I cannot change the brightness on this screen.")
    return False, "I can't do that from the website yet."


class Handler(BaseHTTPRequestHandler):
    server_version = "JarvisBridge/1"

    def _origin_ok(self):
        return self.headers.get("Origin", "") in ALLOWED

    def _send(self, code, data=None):
        body = json.dumps(data or {}).encode("utf-8")
        self.send_response(code)
        o = self.headers.get("Origin", "")
        if o in ALLOWED:
            self.send_header("Access-Control-Allow-Origin", o)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204 if self._origin_ok() else 403)

    def do_GET(self):
        if not self._origin_ok():
            return self._send(403, {"ok": False})
        if self.path.split("?")[0] == "/status":
            return self._send(200, {"ok": True, "pc": AUTO.pc_name(), "automation": AUTO.automation_state(), "version": VERSION})
        if self.path.split("?")[0] == "/contacts":                  # pen-drive contacts for the website (this PC only)
            out = []
            for f, key in (("contacts.json", "phone"), ("instagram_contacts.json", "ig")):
                try:
                    for name, val in json.loads((BASE / f).read_text(encoding="utf-8-sig")).items():
                        out.append({"name": str(name).strip().title(), key: str(val).strip().lstrip("@")})
                except Exception:
                    pass
            return self._send(200, {"ok": True, "contacts": out})
        self._send(404, {"ok": False})

    def do_POST(self):
        if not self._origin_ok() or "application/json" not in self.headers.get("Content-Type", ""):
            return self._send(403, {"ok": False, "say": "Not allowed."})
        if self.path != "/do":
            return self._send(404, {"ok": False})
        try:
            req = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)) or b"{}")
        except Exception:
            return self._send(400, {"ok": False, "say": "Bad request."})
        state = AUTO.automation_state()
        if state == "blocked" or (state == "ask" and not ask_permission()):
            log(f"refused (automation blocked): {req}")
            return self._send(200, {"ok": False, "say": "Computer control is blocked on this computer. Run allow_this_computer, or delete it from permissions.json, to allow it."})
        try:
            ok, say = do(req.get("action"), req.get("target"))
        except Exception as e:
            ok, say = False, f"That failed: {e}"
        log(f"{'OK ' if ok else 'ERR'} {req.get('action')}:{req.get('target')!r} -> {say}")
        self._send(200, {"ok": ok, "say": say})

    def log_message(self, *args):
        pass


def main():
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print(f"The JARVIS bridge is already running (port {PORT} is busy).")
        return
    try:
        ctypes.windll.kernel32.SetConsoleTitleW("JARVIS website bridge — keep this window open")
    except Exception:
        pass
    log(f"JARVIS website bridge running on 127.0.0.1:{PORT} for {AUTO.pc_name()} (automation: {AUTO.automation_state()})")
    print("Keep this window open. Close it to stop website automation.")
    srv.serve_forever()


if __name__ == "__main__":
    main()
