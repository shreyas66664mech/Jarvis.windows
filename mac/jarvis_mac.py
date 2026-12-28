#!/usr/bin/env python3
"""J.A.R.V.I.S. for Mac, version 1.12: the helper that lets the JARVIS website control THIS Mac.

Safety:
- it listens only on 127.0.0.1 (this Mac), never on the network or the internet
- it obeys only the JARVIS website (checked by the browser's Origin header)
- the first time, macOS shows a window: "Allow JARVIS to control this Mac?"
- only a fixed list of actions. It never deletes files and never asks for your password.
- messages and emails leave only after the owner said yes to JARVIS
Needs only the Python that comes with Apple's Command Line Tools. Nothing else to install.
Run: python3 jarvis_mac.py     (python3 jarvis_mac.py --reset forgets your Allow / Don't allow answer)"""
import base64
import difflib
import html
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

PORT = 8770
VERSION = "1.12"
HOME = Path.home()
DATA = HOME / "Library" / "Application Support" / "JARVIS"
ALLOWED = {"https://shreyas66664mech.github.io"}
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
ASK_LOCK = threading.Lock()


def run(*args, timeout=30):
    """run one Mac command; returns (worked, text)"""
    try:
        r = subprocess.run(list(args), capture_output=True, text=True, timeout=timeout)
        return r.returncode == 0, (r.stdout if r.returncode == 0 else r.stderr or r.stdout).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def script(source, *args, timeout=30):
    """AppleScript. Words from the user are passed as arguments, never pasted into the script."""
    return run("osascript", "-e", "on run argv\n" + source + "\nend run", *args, timeout=timeout)


def load(name, default):
    try:
        return json.loads((DATA / name).read_text(encoding="utf-8"))
    except Exception:
        return default


def save(name, value):
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / name).write_text(json.dumps(value), encoding="utf-8")


# ---------------------------------------------------------------- permission
def allowed():
    with ASK_LOCK:
        state = load("permission.json", None)
        if state is None:
            ok, out = script('set r to display dialog "The JARVIS website wants to control this Mac: open and close apps, settings, '
                             'volume, files, reminders, notes, look at the screen, send messages after your yes, lock, restart or shut down." & return & return & "Allow it?" with title "J.A.R.V.I.S." '
                             'buttons {"Don\'t allow", "Allow"} default button "Don\'t allow" with icon caution giving up after 60\n'
                             'if gave up of r then return "later"\nreturn button returned of r', timeout=90)
            if not ok or out == "later":
                return False                                    # no answer: ask again next time
            state = out == "Allow"
            save("permission.json", state)
        return bool(state)


HINT = " If macOS asked for permission, allow it in System Settings, Privacy and Security, then try again."


# ---------------------------------------------------------------- apps
def apps():
    found = {}
    for d in ("/System/Applications", "/System/Applications/Utilities", "/Applications", "/Applications/Utilities", str(HOME / "Applications")):
        try:
            for p in Path(d).glob("*.app"):
                found[p.stem.lower()] = p.stem
        except OSError:
            pass
    found.setdefault("finder", "Finder")
    found.setdefault("safari", "Safari")
    return found


NICK = {"chrome": "google chrome", "vs code": "visual studio code", "vscode": "visual studio code", "word": "microsoft word",
        "excel": "microsoft excel", "powerpoint": "microsoft powerpoint", "settings": "system settings", "system preferences": "system settings",
        "files": "finder", "file explorer": "finder", "gallery": "photos", "camera": "photo booth", "notepad": "textedit", "browser": "safari"}


def find_app(name):
    n = re.sub(r"\b(the|app|application|please)\b", " ", str(name).lower())
    n = re.sub(r"\s+", " ", n).strip()
    if str(name).strip().lower() in ("app store", "the app store"):
        n = "app store"
    if not n:
        return None
    have = apps()
    n = NICK.get(n, n)
    if n in have:
        return have[n]
    part = sorted((k for k in have if re.search(r"\b" + re.escape(n) + r"\b", k)), key=len)
    if part:
        return have[part[0]]
    near = difflib.get_close_matches(n, have, 1, 0.8)
    return have[near[0]] if near else None


def do_app(t):
    name = find_app(t)
    if not name:
        return False, f"I could not find an app called {t} on this Mac."
    ok, _ = run("open", "-a", name)
    return ok, f"Opening {name}." if ok else f"I could not open {name}."


def do_quit(t):
    name = find_app(t)
    if not name:
        return False, f"I could not find an app called {t} on this Mac."
    if name == "Finder":
        return False, "Finder always stays open on a Mac."
    ok, out = script('if application (item 1 of argv) is not running then return "off"\ntell application (item 1 of argv) to quit\nreturn "ok"', name, timeout=20)
    if ok and out == "off":
        return True, f"{name} is not open."
    return ok, f"Closing {name}." if ok else f"{name} did not close. It may be asking about unsaved work." + HINT


# ---------------------------------------------------------------- settings, sound, screen
PANES = {"wifi": "com.apple.wifi-settings-extension", "bluetooth": "com.apple.BluetoothSettings", "display": "com.apple.Displays-Settings.extension",
         "sound": "com.apple.Sound-Settings.extension", "battery": "com.apple.Battery-Settings.extension",
         "notifications": "com.apple.Notifications-Settings.extension", "privacy": "com.apple.settings.PrivacySecurity.extension",
         "wallpaper": "com.apple.Wallpaper-Settings.extension", "storage": "com.apple.settings.Storage", "keyboard": "com.apple.Keyboard-Settings.extension",
         "general": "com.apple.systempreferences.GeneralSettings", "update": "com.apple.Software-Update-Settings.extension"}


def do_settings(t):
    k = t.lower().strip().replace(" ", "_").replace("wi-fi", "wifi")
    if k in ("dark_mode", "light_mode"):
        ok, _ = script('tell application "System Events" to tell appearance preferences to set dark mode to ((item 1 of argv) is "on")',
                       "on" if k == "dark_mode" else "off")
        return ok, ("Dark mode on." if k == "dark_mode" else "Light mode on.") if ok else "I could not change the look." + HINT
    pane = PANES.get(k)
    ok, _ = run("open", "x-apple.systempreferences:" + pane) if pane else run("open", "-a", "System Settings")
    return ok, f"Opening {k.replace('_', ' ') if pane else 'system'} settings." if ok else "I could not open the settings."


def volume():
    ok, out = script("return output volume of (get volume settings)")
    return int(out) if ok and out.isdigit() else None


def set_volume(v):
    v = max(0, min(100, int(v)))
    ok, _ = script("set volume output volume ((item 1 of argv) as integer)", str(v))
    return ok, f"Volume {v} percent." if ok else "I could not change the volume on this sound output."


PLAYER = {"play_pause": "playpause", "play": "playpause", "pause": "playpause", "stop": "pause", "next": "next track", "previous": "previous track"}


def do_media(t):
    k = t.lower().strip().replace(" ", "_")
    if k.startswith("volume:"):
        try:
            return set_volume(float(k.split(":", 1)[1].strip("%_")))
        except ValueError:
            return False, "Tell me the volume as a number."
    if k in ("volume_up", "volume_down"):
        v = volume()
        return set_volume(v + (10 if k == "volume_up" else -10)) if v is not None else (False, "I could not read the volume.")
    if k in ("mute", "unmute"):
        ok, _ = script('set volume output muted ((item 1 of argv) is "mute")', k)
        return ok, ("Muted." if k == "mute" else "Sound is on.") if ok else "I could not change the sound."
    if k in PLAYER:
        for app in ("Spotify", "Music"):
            ok, out = script('if application (item 1 of argv) is running then return "yes"', app)
            if ok and out == "yes":
                ok, _ = script(f'tell application "{app}" to {PLAYER[k]}')
                return ok, "Done." if ok else f"I could not control {app}." + HINT
        return False, "Open Music or Spotify first. I can only control those two."
    return False, "I don't know that media control."


# ---------------------------------------------------------------- tidy a folder (moves only, never deletes, can be undone)
KINDS = {"Pictures": "jpg jpeg png gif heic webp bmp tiff svg", "Videos": "mp4 mov mkv avi webm m4v", "Music": "mp3 wav m4a aac flac ogg aiff",
         "Documents": "pdf doc docx txt rtf odt pages xls xlsx csv numbers ppt pptx key epub md", "Archives": "zip rar 7z tar gz", "Apps": "dmg pkg",
         "Code": "py js ts html css java c cpp swift json ipynb"}
KIND = {e: k for k, v in KINDS.items() for e in v.split()}
FOLDERS = {"downloads": "Downloads", "desktop": "Desktop", "documents": "Documents", "pictures": "Pictures", "music": "Music", "videos": "Movies", "movies": "Movies"}


def free_name(p):
    q, i = p, 2
    while q.exists():
        q, i = p.with_name(f"{p.stem} ({i}){p.suffix}"), i + 1
    return q


def do_organize(t):
    k = t.lower().strip() or "downloads"
    if k.startswith("undo"):
        n = 0
        for old, new in reversed(load("organized.json", [])):
            if Path(new).exists() and not Path(old).exists():
                shutil.move(new, old)
                n += 1
        save("organized.json", [])
        return True, f"Put back {n} files." if n else "There is nothing to undo."
    if k not in FOLDERS:
        return False, "I can tidy Downloads, Desktop, Documents, Pictures, Music and Movies."
    d = HOME / FOLDERS[k]
    moved, counts = [], {}
    try:
        for p in sorted(d.iterdir()):
            kind = KIND.get(p.suffix.lower().lstrip("."))
            if not kind or not p.is_file() or p.is_symlink() or p.name.startswith("."):
                continue
            (d / kind).mkdir(exist_ok=True)
            new = free_name(d / kind / p.name)
            shutil.move(str(p), str(new))
            moved.append([str(p), str(new)])
            save("organized.json", moved)
            counts[kind] = counts.get(kind, 0) + 1
    except OSError:
        return False, f"I could not tidy {k}." + HINT
    if not moved:
        return True, f"{k.title()} is already tidy."
    return True, f"Organised {len(moved)} files in {k}: " + ", ".join(f"{v} {n}" for n, v in counts.items()) + ". Say undo organise to put them back."


# ---------------------------------------------------------------- the Mac itself
def battery():
    ok, out = run("pmset", "-g", "batt")
    m = re.search(r"(\d+)%;\s*([a-z ]+)", out) if ok else None
    return f"Battery is at {m[1]} percent, {m[2].strip()}." if m else "This Mac has no battery."


def health():
    d = shutil.disk_usage(str(HOME))
    ok, out = run("memory_pressure", "-Q")
    m = re.search(r"free percentage:\s*(\d+)%", out) if ok else None
    return (f"Memory is {100 - int(m[1])} percent used. " if m else "") + f"The disk has {d.free // 10**9} gigabytes free. " + battery()


POWER = {"sleep": ("sleep", "Going to sleep."), "restart": ("restart", "Restarting the Mac. Apps with unsaved work will ask you first."),
         "shut_down": ("shut down", "Shutting down the Mac. Apps with unsaved work will ask you first.")}


def do_system(t):
    k = t.lower().strip().replace(" ", "_").replace("shutdown", "shut_down")
    if k == "health":
        return True, health()
    if k == "battery":
        return True, battery()
    if k == "lock":
        ok, _ = script('tell application "System Events" to keystroke "q" using {control down, command down}')
        return ok, "Locking the Mac." if ok else "I could not lock the Mac." + HINT
    if k == "screenshot":
        p = free_name(HOME / "Desktop" / time.strftime("JARVIS screenshot %Y-%m-%d %H.%M.%S.png"))
        ok, _ = run("screencapture", "-x", str(p))
        return (True, "Screenshot saved on the Desktop.") if ok and p.exists() else (False, "I could not take a screenshot." + HINT)
    if k in ("brightness_up", "brightness_down"):
        ok, _ = script(f'tell application "System Events"\nrepeat 3 times\nkey code {144 if k == "brightness_up" else 145}\nend repeat\nend tell')
        return ok, "Brighter." if ok and k == "brightness_up" else "Darker." if ok else "I could not change the brightness." + HINT
    if k in POWER:
        word, text = POWER[k]
        ok, _ = script(f'tell application "System Events" to {word}')          # the normal Apple way: every app may ask to save
        return ok, text if ok else f"I could not {word} the Mac." + HINT
    return False, "I can't do that on the Mac yet."


def do_shortcut(t):
    ok, out = run("shortcuts", "list")
    names = out.splitlines() if ok else []
    if not t or t.lower() == "list":
        return True, "Your shortcuts: " + ", ".join(names[:15]) if names else "You have no shortcuts."
    hit = difflib.get_close_matches(t.lower(), [n.lower() for n in names], 1, 0.7)
    if not hit:
        return False, f"I could not find a shortcut called {t}."
    name = next(n for n in names if n.lower() == hit[0])
    ok, _ = run("shortcuts", "run", name, timeout=120)
    return ok, f"{name} finished." if ok else f"{name} did not work."


# ---------------------------------------------------------------- messages (only after the owner's yes), reminders, notes
SEND = {
    "imessage": 'tell application "Messages"\nset s to 1st account whose service type = iMessage\nsend (item 2 of argv) to participant (item 1 of argv) of s\nend tell',
    "mail": 'tell application "Mail"\nset m to make new outgoing message with properties {subject:(item 3 of argv), content:(item 2 of argv), visible:false}\n'
            'tell m to make new to recipient at end of to recipients with properties {address:(item 1 of argv)}\nsend m\nend tell',
}
FRONT = 'tell application "System Events" to return name of first application process whose frontmost is true'
RETURN = 'tell application "System Events" to key code 36'
REMIND = ('set d to current date\nset day of d to 1\nset year of d to (item 2 of argv) as integer\nset month of d to (item 3 of argv) as integer\n'
          'set day of d to (item 4 of argv) as integer\nset time of d to (item 5 of argv) as integer\n'
          'tell application "Reminders" to make new reminder with properties {name:(item 1 of argv), remind me date:d}')
NOTE = 'tell application "Notes" to make new note with properties {body:(item 1 of argv)}'


def do_send(d):
    if not isinstance(d, dict) or d.get("yes") is not True:
        return False, "I send nothing before you say yes."
    app, to, text = str(d.get("app", "")), str(d.get("to", "")).strip(), str(d.get("text", "")).strip()[:2000]
    if not text:
        return False, "The message is empty."
    if not re.fullmatch(r"\S+@\S+\.\S+" if app == "mail" else r"\+?\d{8,15}", to):
        return False, "That address or number is not complete."
    if app == "imessage":
        ok, _ = script(SEND[app], to, text, timeout=90)
        return ok, "I sent it with Messages." if ok else "Messages could not send it. Check that you are signed in." + HINT
    if app == "mail":
        ok, _ = script(SEND[app], to, text, str(d.get("subject") or "Message")[:150], timeout=90)
        return ok, "I sent the email." if ok else "Mail could not send it. Check that your account is set up." + HINT
    if app == "whatsapp":
        if not find_app("whatsapp"):
            return False, "WhatsApp is not installed on this Mac."
        ok, _ = run("open", f"whatsapp://send?phone={to.lstrip('+')}&text={quote(text)}")
        for _ in range(12):                                     # wait until the chat is in front, then press Return once
            time.sleep(1)
            seen, front = script(FRONT)
            if ok and seen and "whatsapp" in front.lower():
                time.sleep(2.5)
                seen, front = script(FRONT)
                if seen and "whatsapp" in front.lower():
                    ok, _ = script(RETURN)
                    return ok, "I pressed send in WhatsApp. Please check it once." if ok else "The chat is open. Press Return to send it." + HINT
        return False, "WhatsApp did not come to the front, so I did not press send."
    return False, "I can't send with that app."


def do_reminder(d):
    try:
        text, w = str(d["text"]).strip()[:200], datetime.fromisoformat(d["when"])
    except Exception:
        return False, "I need the text and the time."
    ok, _ = script(REMIND, text, str(w.year), str(w.month), str(w.day), str(w.hour * 3600 + w.minute * 60), timeout=90)
    return ok, "The reminder is in Apple Reminders." if ok else "Apple Reminders did not take it." + HINT


def do_note(t):
    if not t:
        return False, "What should the note say?"
    ok, _ = script(NOTE, html.escape(t).replace("\n", "<br>"), timeout=90)
    return ok, "The note is in Apple Notes." if ok else "Apple Notes did not take it." + HINT


# ---------------------------------------------------------------- links, files, screen, clipboard
def do_url(t):
    if not re.match(r"https?://[^\s/]+", t):
        return False, "That is not a web address."
    ok, _ = run("open", t)
    return ok, "It is open in the browser." if ok else "I could not open it."


SAFE_TO_OPEN = {e for k, v in KINDS.items() if k not in ("Code", "Apps", "Archives") for e in v.split()}


def do_file(t):
    words = [w for w in re.findall(r"\w+", t.lower()) if w not in ("the", "my", "file", "a", "called", "named", "open", "find")]
    if not words:
        return False, "Which file?"
    ok, out = run("mdfind", "-onlyin", str(HOME), "-name", max(words, key=len))
    hits = [Path(x) for x in out.splitlines() if ok and "/Library/" not in x and "/." not in x]
    if not hits:                                                # Spotlight is off or not ready: look in the usual folders
        for d in ("Desktop", "Documents", "Downloads"):
            hits += [p for p in (HOME / d).glob("*") if not p.name.startswith(".")]
    hits = [p for p in hits if all(w in p.name.lower() for w in words)]
    hits.sort(key=lambda p: (-p.stat().st_mtime if p.exists() else 0))
    if not hits:
        return False, f"I could not find a file called {t}."
    p = hits[0]
    if p.is_dir() and p.suffix != ".app" or p.suffix.lower().lstrip(".") in SAFE_TO_OPEN:
        ok, _ = run("open", str(p))
        return ok, f"Opening {p.name}." if ok else f"I could not open {p.name}."
    ok, _ = run("open", "-R", str(p))                           # programs and scripts are only shown, never started
    return ok, f"I found {p.name} and show it in Finder."


def do_screen(_):
    with BAR.hidden(), tempfile.TemporaryDirectory() as d:
        p = Path(d) / "screen.jpg"
        ok, _ = run("screencapture", "-x", "-m", "-t", "jpg", str(p))
        if not ok or not p.exists():
            return False, "I could not look at the screen." + HINT
        run("sips", "-Z", "1600", str(p))
        return True, "Here is the screen.", base64.b64encode(p.read_bytes()).decode()


def do_clipboard(_):
    ok, out = run("pbpaste")
    return (True, "You copied: " + out[:600]) if ok and out else (True, "Nothing is copied.")


# ---------------------------------------------------------------- the bar at the top (version 1.12)
class Bar:
    """hands what the page says to the see-through window (jarvis_bar.js). It draws only; clicks go through it."""
    def __init__(self):
        self.lock, self.steps, self.n, self.open, self.hide, self.proc, self.born = threading.Lock(), [], 0, False, False, None, 0

    def write(self):
        DATA.mkdir(parents=True, exist_ok=True)
        new = DATA / "bar.new"
        new.write_text(json.dumps({"open": self.open, "hide": self.hide, "steps": self.steps}), encoding="utf-8")
        new.replace(DATA / "bar.json")

    @staticmethod
    def clean(d):
        """only the known fields, only plain text"""
        o, text = {}, lambda v, n: str(v or "")[:n]
        for k in ("open", "portal", "mine", "say", "said"):
            if k in d:
                o[k] = bool(d[k])
        for k, top in (("mode", 3), ("secs", 600), ("keep", 600)):
            if isinstance(d.get(k), (int, float)):
                o[k] = max(0, min(top, d[k]))
        if "line" in d:
            o["line"] = text(d["line"], 200)
        if re.fullmatch(r"[\w ]{2,20}", str(d.get("name") or "")):
            o["name"] = d["name"]                               # what the owner calls JARVIS
        if re.fullmatch(r"data:image/(webp|png);base64,[A-Za-z0-9+/=]{1,60000}", str(d.get("pet") or "")):
            o["pet"] = d["pet"]
        c = d.get("card")
        if isinstance(c, dict):
            steps = [[text(s[0], 40), text(s[1], 220)] for s in (c.get("steps") or [])[:5] if isinstance(s, list) and len(s) == 2]
            if steps:
                o["card"] = {"kind": text(c.get("kind"), 24), "title": text(c.get("title"), 60), "steps": steps}
        return o

    def put(self, d):
        with self.lock:
            o = self.clean(d)
            if o.get("open") and not self.open:
                self.steps = []
            self.open = o.get("open", self.open)
            self.n += 1
            self.steps = (self.steps + [{"n": self.n, "d": o}])[-40:]
            self.write()
            if self.open and self.proc is not None and self.proc.poll() is not None and time.time() - self.born < 20:
                return False                                    # the window stopped at once: the page shows the bar itself (see bar.log)
            if self.open and (self.proc is None or self.proc.poll() is not None):
                self.born = time.time()
                here = Path(__file__).resolve().parent
                try:
                    self.proc = subprocess.Popen(["osascript", "-l", "JavaScript", str(here / "jarvis_bar.js"), str(here), str(DATA / "bar.json")],
                                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(DATA / "bar.log", "wb"))
                except OSError:
                    return False
            return True

    @contextmanager
    def hidden(self):
        """JARVIS looks at the screen without seeing its own bar"""
        if not self.open:
            yield
            return
        with self.lock:
            self.hide = True
            self.write()
        time.sleep(0.3)
        try:
            yield
        finally:
            with self.lock:
                self.hide = False
                self.write()


BAR = Bar()


def do_bar(d):
    return (BAR.put(d), "") if isinstance(d, dict) else (False, "")


ACTIONS = {"bar": do_bar, "send": do_send, "reminder": do_reminder, "note": do_note, "url": do_url, "file": do_file, "screen": do_screen, "clipboard": do_clipboard,
           "app": do_app, "quit": do_quit, "settings": do_settings, "media": do_media, "organize": do_organize, "system": do_system, "script": do_shortcut, "shortcut": do_shortcut}


def do(action, target):
    f = ACTIONS.get(str(action or "").lower().strip())
    if not f:
        return False, "I can't do that on the Mac yet."
    if f in (do_send, do_reminder, do_bar):                             # these need several fields
        return f(target)
    return f(str(target or "").strip()[:2000])


# ---------------------------------------------------------------- the door for the website
class Handler(BaseHTTPRequestHandler):
    server_version = "JarvisMac/1"

    def _ok(self):
        return self.headers.get("Origin", "") in ALLOWED and self.headers.get("Host", "") in HOSTS

    def _send(self, code, data=None):
        body = json.dumps(data or {}).encode("utf-8")
        self.send_response(code)
        if self._ok():
            self.send_header("Access-Control-Allow-Origin", self.headers["Origin"])
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body) if code != 204 else 0))
        self.end_headers()
        if code != 204:
            self.wfile.write(body)

    def do_OPTIONS(self):
        self._send(204 if self._ok() else 403)

    def do_GET(self):
        if not self._ok():
            return self._send(403, {"ok": False})
        path = self.path.split("?")[0]
        if path == "/status":
            state = load("permission.json", None)
            return self._send(200, {"ok": True, "pc": platform.node().split(".")[0] or "this Mac", "version": VERSION, "mac": True,
                                    "automation": "ask" if state is None else "allowed" if state else "blocked"})
        if path == "/contacts":
            return self._send(200, {"ok": True, "contacts": []})
        self._send(404, {"ok": False})

    def do_POST(self):
        if not self._ok() or "application/json" not in self.headers.get("Content-Type", ""):
            try:
                self.rfile.read(max(0, min(int(self.headers.get("Content-Length", 0)), 90000)))     # thrown away, so the line closes cleanly
            except (ValueError, OSError):
                pass
            return self._send(403, {"ok": False, "say": "Not allowed."})
        if self.path != "/do":
            return self._send(404, {"ok": False})
        try:
            req = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 90000)) or b"{}")
            action, target = req.get("action"), req.get("target")
        except Exception:
            return self._send(400, {"ok": False, "say": "Bad request."})
        if not allowed():
            return self._send(200, {"ok": False, "say": "Control of this Mac is not allowed. To change that, run the helper once with the word --reset."})
        try:
            ok, say, *image = do(action, target)
        except Exception as e:
            ok, say, image = False, f"That failed: {e}", []
        if action != "bar":
            print(time.strftime("%H:%M:%S"), "OK " if ok else "NO ", action, "->", "(your copied text)" if action == "clipboard" else say, flush=True)
        self._send(200, {"ok": ok, "say": say, **({"image": image[0]} if image else {})})

    def log_message(self, *args):
        pass


def main():
    if "--reset" in sys.argv:
        (DATA / "permission.json").unlink(missing_ok=True)
        print("Done. JARVIS will ask you again.")
        return
    if sys.platform != "darwin":
        print("This helper is only for a Mac.")
        return
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print("The JARVIS Mac helper is already running.")
        return
    print("J.A.R.V.I.S. for Mac", VERSION, "is running.\nKeep this window open. Close it to stop JARVIS from controlling this Mac.\n"
          "In Chrome, say: Hey Jarvis, automation mode on.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
