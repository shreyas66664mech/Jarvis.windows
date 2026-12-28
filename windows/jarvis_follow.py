"""FOLLOW_OPEN_PATCH: JARVIS follows you step by step.
"open settings" -> "open user" (opens inside Settings) -> "open sign-in options" ...
"open documents" -> "open college" (folder inside Documents) -> "open notes.pdf" (opens the file).
"go back" goes up one step.  Works instantly, no internet needed.
"""
import difflib, os, re, subprocess, time
import jarvis_screen as SCREEN          # SCREEN_PATCH: sees the live screen
from pathlib import Path

TIMEOUT = 240                      # seconds the place is remembered after the last step
FOCUS = {"kind": "", "where": "", "t": 0.0}
_NOWIN = 0x08000000

# spoken name -> (ms-settings page, label)
SETTINGS = {
    "settings": ("", "Settings"), "home": ("", "Settings"),
    "system": ("system", "System"), "display": ("display", "Display"), "screen": ("display", "Display"),
    "brightness": ("display", "Display"), "sound": ("sound", "Sound"), "volume": ("sound", "Sound"),
    "notifications": ("notifications", "Notifications"), "power": ("powersleep", "Power"),
    "battery": ("batterysaver", "Battery"), "storage": ("storagesense", "Storage"),
    "clipboard": ("clipboard", "Clipboard"), "multitasking": ("multitasking", "Multitasking"),
    "about": ("about", "About"), "bluetooth": ("bluetooth", "Bluetooth and devices"),
    "devices": ("bluetooth", "Bluetooth and devices"), "printers": ("printers", "Printers"),
    "mouse": ("mousetouchpad", "Mouse"), "touchpad": ("devices-touchpad", "Touchpad"),
    "keyboard": ("typing", "Typing"), "typing": ("typing", "Typing"),
    "wifi": ("network-wifi", "Wi-Fi"), "wi fi": ("network-wifi", "Wi-Fi"), "internet": ("network", "Network"),
    "network": ("network", "Network"), "hotspot": ("network-mobilehotspot", "Mobile hotspot"),
    "vpn": ("network-vpn", "VPN"), "airplane mode": ("network-airplanemode", "Airplane mode"),
    "personalization": ("personalization", "Personalisation"), "background": ("personalization-background", "Background"),
    "wallpaper": ("personalization-background", "Background"), "themes": ("themes", "Themes"),
    "colors": ("colors", "Colours"), "colours": ("colors", "Colours"), "dark mode": ("colors", "Colours"),
    "lock screen": ("lockscreen", "Lock screen"), "taskbar": ("taskbar", "Taskbar"), "start": ("personalization-start", "Start"),
    "fonts": ("fonts", "Fonts"), "apps": ("appsfeatures", "Installed apps"), "installed apps": ("appsfeatures", "Installed apps"),
    "default apps": ("defaultapps", "Default apps"), "startup": ("startupapps", "Startup apps"),
    "startup apps": ("startupapps", "Startup apps"), "accounts": ("accounts", "Accounts"),
    "account": ("accounts", "Accounts"), "user": ("accounts", "Accounts"), "users": ("accounts", "Accounts"),
    "your info": ("yourinfo", "Your info"), "profile": ("yourinfo", "Your info"),
    "sign in options": ("signinoptions", "Sign-in options"), "password": ("signinoptions", "Sign-in options"),
    "pin": ("signinoptions", "Sign-in options"), "email": ("emailandaccounts", "Email and accounts"),
    "family": ("family-group", "Family"), "other users": ("otherusers", "Other users"),
    "backup": ("backup", "Windows backup"), "time": ("dateandtime", "Date and time"),
    "date": ("dateandtime", "Date and time"), "language": ("regionlanguage", "Language and region"),
    "region": ("regionlanguage", "Language and region"), "gaming": ("gaming", "Gaming"),
    "accessibility": ("easeofaccess", "Accessibility"),   # FAST_TIMEOUT_PATCH: words the offline ear hears instead
    "absolutely": ("easeofaccess", "Accessibility"), "access": ("easeofaccess", "Accessibility"),
    "ease of access": ("easeofaccess", "Accessibility"), "accessible": ("easeofaccess", "Accessibility"),
    "excess ability": ("easeofaccess", "Accessibility"), "blue tooth": ("bluetooth", "Bluetooth and devices"),
    "why fi": ("network-wifi", "Wi-Fi"), "wifey": ("network-wifi", "Wi-Fi"), "privacy": ("privacy", "Privacy and security"),
    "security": ("windowsdefender", "Windows Security"), "camera": ("privacy-webcam", "Camera permissions"),
    "microphone": ("privacy-microphone", "Microphone permissions"), "location": ("privacy-location", "Location"),
    "update": ("windowsupdate", "Windows Update"), "windows update": ("windowsupdate", "Windows Update"),
}


def _home(name):
    h = Path.home()
    for p in (h / "OneDrive" / name, h / name):
        if p.is_dir():
            return p
    return None


def _known(name):
    n = name.strip()
    m = re.fullmatch(r"([a-z])\s*(?:drive|colon|:)?", n)
    if m and len(n) <= 8 and Path(m.group(1).upper() + ":\\").exists():
        return Path(m.group(1).upper() + ":\\")
    if n in ("pen drive", "pendrive", "usb", "usb drive"):
        return Path(Path(__file__).resolve().anchor)
    table = {"documents": "Documents", "document": "Documents", "my documents": "Documents",
             "downloads": "Downloads", "download": "Downloads", "desktop": "Desktop",
             "pictures": "Pictures", "photos": "Pictures", "music": "Music", "videos": "Videos",
             "screenshots": "Pictures/Screenshots"}
    if n in table:
        return _home(table[n])
    if n in ("home", "home folder", "user folder", "my folder"):
        return Path.home()
    if n in ("files", "file explorer", "explorer", "this pc", "my computer", "computer"):
        return "this pc"
    return None


def _clean(text):
    t = str(text or "").casefold().strip(" .!?,")
    t = re.sub(r"^(hey\s+)?jarvis[, ]+", "", t)
    t = re.sub(r"^(please|can you|could you|now)\s+", "", t)
    t = t.replace(" dot ", ".").replace("-", " ")
    return t


def _alive():
    return FOCUS["kind"] and time.time() - FOCUS["t"] < TIMEOUT


def remember(kind, where=""):
    FOCUS.update(kind=kind, where=str(where), t=time.time())


def _settings(page):
    os.startfile("ms-settings:" + page)
    remember("settings", page)


def _explorer(path):
    """Show the folder, reusing the Explorer window that is already showing the last folder."""
    if path == "this pc":
        os.startfile("explorer.exe"); remember("folder", "this pc"); return
    cur = FOCUS["where"] if FOCUS["kind"] == "folder" and _alive() else ""
    done = False
    if cur:
        q = lambda s: s.replace("'", "''")
        ps = ("$w=(New-Object -ComObject Shell.Application).Windows()|?{try{$_.Document.Folder.Self.Path -eq '%s'}catch{$false}}"
              "|select -First 1; if($w){$w.Navigate('%s'); 'ok'}" % (q(cur if cur != "this pc" else "::{20D04FE0-3AEA-1069-A2D8-08002B30309D}"), q(str(path))))
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True,
                                 text=True, timeout=6, creationflags=_NOWIN).stdout
            done = "ok" in out
        except Exception:
            done = False
    if not done:
        os.startfile(str(path))
    remember("folder", str(path))


def _pick(name, choices, cutoff):
    if name in choices:
        return name
    words = [c for c in choices if re.search(r"\b" + re.escape(name) + r"\b", c)]
    if len(words) == 1:
        return words[0]
    m = difflib.get_close_matches(name, choices, 1, cutoff)
    return m[0] if m else None


def _in_folder(name):
    base = FOCUS["where"]
    if base == "this pc":
        p = _known(name)
        return p if isinstance(p, Path) else None
    try:
        items = {e.name.casefold(): e for e in os.scandir(base) if not e.name.startswith(("$", "."))}
    except OSError:
        return None
    stems = {}
    for k, e in items.items():
        stems.setdefault(k, e); stems.setdefault(os.path.splitext(k)[0], e)
    k = _pick(name, list(stems), 0.8)
    return Path(stems[k].path) if k else None


APP_NAMES = {"chrome", "edge", "notepad", "calculator", "paint", "camera", "word", "excel", "whatsapp",
             "instagram", "youtube", "spotify", "google", "gmail", "browser", "telegram", "vs code", "code"}
FILLERS = r"\b(okay|ok|now|please|due to|then|and then|can you|could you|i want to|i want|in that|in it|there|just|kindly)\b"
VERBS = r"(?:open up|open|go to|go into|go inside|click on|click|select|show me|show|press|tap on|tap|enter)"


def _loose(text):
    t = _clean(text)
    t = re.sub(r"^((okay|ok|hey)\s+)*jarvis\b[, ]*", "", t)
    t = re.sub(FILLERS, " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _live():
    """SCREEN_PATCH: what is on the screen right now -> (kind, hwnd, folder)."""
    try:
        hwnd, title, exe = SCREEN.front_window()
    except Exception:
        return "", 0, ""
    if not hwnd:
        return "", 0, ""
    kind = SCREEN.kind_of(title, exe)
    folder = SCREEN.explorer_folder(hwnd) if kind == "explorer" else ""
    if kind == "explorer" and not folder:
        kind = "app"                       # desktop / taskbar etc.
    return kind, hwnd, folder


def _settings_target(name, hwnd, say):
    k = _pick(name, [x for x in SETTINGS if x not in ("settings", "home")], 0.86)
    if k:
        page, label = SETTINGS[k]
        _settings(page); say("Opening " + label + "."); return "settings " + page
    if hwnd:
        got = SCREEN.find_and_click(hwnd, name, 0.8)
        if got:
            remember("settings", "?"); say("Opening " + got + "."); return "clicked " + got
    say("I can't see " + name + " on this screen.")
    return "not found " + name


def follow_open(text, say=None):
    try:                                                       # MODES_PLUS_PATCH: read aloud, eye care, screen time
        import jarvis_modes_plus as _MP
        _r = _MP.handle(text, say)
        if _r:
            return _r
    except Exception as _e:
        print("modes plus failed:", repr(_e))
    try:                                                       # AD_SKIP_PATCH: "skip ad" -> press YouTube's Skip
        import jarvis_adskip as _AD
        if _AD.is_skip_command(text):
            return _AD.skip_when_ready(say)
    except Exception:
        pass
    try:                                                       # FILES_WEB_PATCH: files + web jobs
        import jarvis_files as _FW
        _r = _FW.handle(text, say)
        if _r:
            return _r
    except Exception as _e:
        print("files/web failed:", repr(_e))
    """Returns a short description if it handled the command, otherwise None (JARVIS asks Gemini as before)."""
    say = say or (lambda s: None)
    t = _loose(text)
    if not t:
        return None
    words = t.split()
    kind, hwnd, folder = "", 0, ""

    # ---- go back (short phrase anywhere: "okay go back", "due to go back") ----
    if len(_clean(text).split()) <= 5 and re.search(r"\b(go back|back|go up|previous page|previous folder|one step back)\b", t) \
            and t not in ("go",) and not re.search(r"\bback (to|up) ", t):
        kind, hwnd, folder = _live()
        if kind == "explorer":
            parent = Path(folder).parent
            remember("folder", folder)
            if str(parent) != folder:
                _explorer(parent); say("Back to " + (parent.name or str(parent)) + "."); return "back " + str(parent)
            return "back top"
        if kind == "settings":
            SCREEN.alt_left(hwnd); remember("settings", "?"); say("Going back."); return "back settings"
        if hwnd:
            SCREEN.alt_left(hwnd); say("Going back."); return "back app"
        return None

    # ---- find the verb anywhere ----
    hint = ""
    if re.search(r"\bsettings?\b", t):
        hint = "settings"
    m = None
    for m in re.finditer(r"\b" + VERBS + r"\s+(.+)$", t):
        pass                                   # keep the last verb: "the setting go to the accessibility"
    if not m:
        kind, hwnd, folder = _live()
        if (kind == "settings" or (not kind and FOCUS["kind"] == "settings" and _alive())) \
                and t in SETTINGS and t not in ("settings", "home"):
            page, label = SETTINGS[t]          # just the page name, while in Settings
            _settings(page); say("Opening " + label + "."); return "settings " + page
        return None
    verb = re.match(VERBS, m.group(0)).group(0)
    name = m.group(1).strip()
    name = re.sub(r"^(the|my|a|an)\s+", "", name)
    name = re.sub(r"\s+(in|inside|from|on) (the )?(settings?|it|this|this page|that|screen|this screen|window)$", "", name)
    name = re.sub(r"\s+(folder|file|page|option|options|section|tab|button|menu|settings?)$", "", name).strip()
    name = re.sub(r"^(the|my)\s+", "", name).strip()
    if not name:
        return None
    if name in ("settings", "setting", "windows settings"):
        _settings(""); say("Opening Settings."); return "settings"
    if (name in APP_NAMES or name.split()[0] in APP_NAMES) and name not in SETTINGS:
        return None                            # "open chrome", "open whatsapp": JARVIS opens the app as before

    kind, hwnd, folder = _live()
    if not kind and _alive():                  # cannot see the screen: use what JARVIS last opened
        kind = "settings" if FOCUS["kind"] == "settings" else ("explorer" if FOCUS["kind"] == "folder" else "")
        folder = FOCUS["where"] if FOCUS["kind"] == "folder" else ""

    # ---- "open X in settings" while Settings is not in front ----
    if hint == "settings" and kind != "settings":
        k = _pick(name, [x for x in SETTINGS if x not in ("settings", "home")], 0.86)
        if k:
            page, label = SETTINGS[k]; _settings(page); say("Opening " + label + "."); return "settings " + page
        _settings(""); time.sleep(1.5)
        kind, hwnd, folder = _live()
        if kind == "settings":
            return _settings_target(name, hwnd, say)
        return "settings"

    if kind == "settings":
        return _settings_target(name, hwnd, say)

    if kind == "explorer" and folder:
        remember("folder", folder)
        p = _in_folder(name)
        if p is not None:
            if p.is_dir():
                _explorer(p); say("Opening " + p.name + "."); return "folder " + str(p)
            os.startfile(str(p)); say("Opening " + p.name + "."); return "file " + str(p)
        kp = _known(name)
        if kp is not None:
            _explorer(kp); say("Opening " + (kp if isinstance(kp, str) else (kp.name or str(kp))) + ".")
            return "folder " + str(kp)
        if hwnd:
            got = SCREEN.find_and_click(hwnd, name, 0.8)
            if got:
                say("Opening " + got + "."); return "clicked " + got
        say("I can't see " + name + " in this folder.")
        return "not found " + name

    # ---- known places (documents, e drive, ...) from anywhere ----
    kp = _known(name)
    if kp is not None:
        _explorer(kp); say("Opening " + (kp if isinstance(kp, str) else (kp.name or str(kp))) + "."); return "folder " + str(kp)

    # ---- any other app: click a thing on its screen, only when clearly asked ----
    if kind in ("app",) and hwnd and verb not in ("show", "show me", "go to", "go into", "go inside", "enter"):
        if any(w in APP_NAMES for w in name.split()) or name in APP_NAMES or "." in name and " " not in name \
                or re.search(r"\b(website|site|video|song|search)\b", name):
            return None
        got = SCREEN.find_and_click(hwnd, name, 0.8)
        if got:
            say("Clicked " + got + "."); return "clicked " + got
    return None


def _modes_plus_start():                                       # MODES_PLUS_PATCH: screen time + eye care resume
    try:
        import jarvis_modes_plus as _MP
        _MP.resume()
    except Exception as _e:
        print("modes plus start failed:", repr(_e))


try:
    import threading as _th
    _th.Timer(8, _modes_plus_start).start()
except Exception:
    pass
