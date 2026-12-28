"""BRING_FRONT_PATCH: make windows JARVIS opens (and its own dashboard) come to the FRONT of the screen.
Windows blocks background programs from taking focus; this uses the standard workarounds
(Alt-key tap, attach to the foreground thread, topmost flip) after the window appears.
"""
import ctypes, os, threading, time, webbrowser
from ctypes import wintypes
from urllib.parse import urlparse

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
_ENUM = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
SKIP = ("program manager", "windows input experience", "msctfime ui", "default ime", "")


def _title(h):
    b = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(h, b, 512)
    return b.value


def windows():
    """Visible top-level windows with a title, front to back: {hwnd: title}."""
    out = {}

    def cb(h, _):
        if user32.IsWindowVisible(h) and not user32.GetWindow(h, 4):      # no owner = real app window
            t = _title(h)
            if t.strip().lower() not in SKIP:
                out[h] = t
        return True
    user32.EnumWindows(_ENUM(cb), 0)
    return out


def force_front(hwnd):
    if not hwnd:
        return False
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)                 # restore if minimised
        else:
            user32.ShowWindow(hwnd, 5)
        fg = user32.GetForegroundWindow()
        me = kernel32.GetCurrentThreadId()
        other = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        user32.keybd_event(0x12, 0, 0, 0)              # Alt tap: Windows then allows the focus change
        user32.keybd_event(0x12, 0, 2, 0)
        attached = bool(other and other != me and user32.AttachThreadInput(me, other, True))
        user32.BringWindowToTop(hwnd)
        user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)   # topmost ...
        user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)   # ... then normal again
        ok = bool(user32.SetForegroundWindow(hwnd))
        if attached:
            user32.AttachThreadInput(me, other, False)
        return ok or user32.GetForegroundWindow() == hwnd
    except Exception:
        return False


def front_title(title, exact=False):
    for h, t in windows().items():
        if (t == title) if exact else (title.lower() in t.lower()):
            return force_front(h)
    return False


def _hint(target):
    s = str(target or "")
    if s.startswith("ms-settings:"):
        return "settings"
    if "://" in s:
        host = urlparse(s).netloc.lower().replace("www.", "")
        return host.split(".")[0] if host else ""
    base = os.path.basename(s.rstrip("\\/")) or s
    return os.path.splitext(base)[0].lower()


def after(target, before=None, secs=8.0):
    """In the background: wait for the window that `target` opens, then bring it to the front."""
    hint = _hint(target)
    before = dict(before if before is not None else windows())

    def run():
        end = time.time() + secs
        while time.time() < end:
            time.sleep(0.25)
            now = windows()
            new = [h for h, t in now.items() if h not in before and t != "JARVIS"]
            named = [h for h, t in now.items() if hint and hint in t.lower() and t != "JARVIS"
                     and (h not in before or before.get(h) != t)]
            pick = (named or new or [None])[0]
            if pick:
                time.sleep(0.3)                       # let it finish drawing
                force_front(pick)
                return
        # the page may have opened as a tab in a browser that already showed it: bring any window with the name
        if hint:
            for h, t in windows().items():
                if hint in t.lower() and t != "JARVIS":
                    force_front(h); return
    threading.Thread(target=run, daemon=True).start()


_installed = []


def install():
    """Wrap os.startfile and webbrowser.open so everything JARVIS opens comes to the front."""
    if _installed:
        return
    _installed.append(1)
    orig_start, orig_web = os.startfile, webbrowser.open

    def startfile(path, *a, **k):
        before = windows()
        r = orig_start(path, *a, **k)
        after(path, before)
        return r

    def web_open(url, *a, **k):
        before = windows()
        r = orig_web(url, *a, **k)
        after(url, before)
        return r
    os.startfile = startfile
    webbrowser.open = web_open
