"""ARROW_PATCH: JARVIS moves the real mouse arrow, slowly enough to follow with the eyes, before it clicks anything."""
import contextlib, ctypes, math, os, re, shutil, time
from ctypes import wintypes
from pathlib import Path

BASE = Path(__file__).resolve().parent
u = ctypes.WinDLL("user32")
u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
u.WindowFromPoint.argtypes = [wintypes.POINT]; u.WindowFromPoint.restype = wintypes.HWND
u.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]; u.GetAncestor.restype = wintypes.HWND
u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
BUTTON = {"left": (0x2, 0x4), "right": (0x8, 0x10), "middle": (0x20, 0x40)}


@contextlib.contextmanager
def real():
    """real screen pixels, whatever the Windows scaling is (this thread only)"""
    old = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    try:
        yield
    finally:
        if old:
            u.SetThreadDpiAwarenessContext(ctypes.c_void_p(old))


def where():
    p = wintypes.POINT()
    with real():
        u.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def screen():
    with real():
        return u.GetSystemMetrics(0), u.GetSystemMetrics(1)


def rect(hwnd):
    r = wintypes.RECT()
    with real():
        u.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def _move(x, y):
    """like a hand on the mouse, so that drawing programs notice it too"""
    u.SetCursorPos(int(x), int(y))
    w, h = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
    if 0 <= x < w and 0 <= y < h:
        u.mouse_event(0x8001, int((x + .5) * 65536 / w), int((y + .5) * 65536 / h), 0, 0)


def glide(x, y, stopped=lambda: False, secs=None):
    """False = stopped on the way"""
    x0, y0 = where()
    far = math.hypot(x - x0, y - y0)
    secs = secs if secs is not None else min(0.75, 0.22 + far / 2600)
    t0 = time.perf_counter()
    with real():
        while far > 2:
            if stopped():
                return False
            k = min(1.0, (time.perf_counter() - t0) / max(0.01, secs))
            e = k * k * (3 - 2 * k)                      # starts and ends softly
            _move(x0 + (x - x0) * e, y0 + (y - y0) * e)
            if k >= 1:
                break
            time.sleep(0.012)
    return not stopped()


def click(kind="left", times=1):
    a, b = BUTTON[kind]
    for n in range(times):
        u.mouse_event(a, 0, 0, 0, 0); time.sleep(0.03); u.mouse_event(b, 0, 0, 0, 0)
        if n + 1 < times:
            time.sleep(0.07)


def drag(x1, y1, x2, y2, stopped=lambda: False):
    if not glide(x1, y1, stopped):
        return False
    s = 1 if x2 >= x1 else -1
    with real():
        for k in (2, 0, 1, 0):                           # wake the drawing area up: right after choosing a tool Paint misses the first move
            _move(x1 + k * s, y1); time.sleep(0.09)
    u.mouse_event(2, 0, 0, 0, 0)
    try:
        time.sleep(0.15)
        glide(x1 + 6 * s, y1, secs=0.15); time.sleep(0.05)
        return glide(x2, y2, stopped, secs=max(0.4, min(1.2, math.hypot(x2 - x1, y2 - y1) / 900)))
    finally:
        time.sleep(0.12); u.mouse_event(4, 0, 0, 0, 0); time.sleep(0.5)       # the button is never left pressed


def top_at(x, y):
    """the window that would get a click at this place"""
    with real():
        h = u.WindowFromPoint(wintypes.POINT(int(x), int(y)))
    return int(u.GetAncestor(h, 2) or h or 0) if h else 0


# ------------------------------------------------------------------ pictures: JARVIS edits a COPY, the owner's picture stays as it is
IMAGES = (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif", ".jfif")


def _places():
    out = []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            for n in ("My Pictures", "{374DE290-123F-4565-9164-39C4925E467B}", "Desktop"):
                with contextlib.suppress(OSError):
                    out.append(Path(os.path.expandvars(winreg.QueryValueEx(k, n)[0])))
    except OSError:
        out = [Path.home() / n for n in ("Pictures", "Downloads", "Desktop")]
    return out


def find_image(name="", places=None):
    """the picture whose file name fits, else None; no name = the newest one"""
    found, end = [], time.time() + 4
    for root in places or _places():
        for d, sub, files in os.walk(root):
            if len(Path(d).relative_to(root).parts) >= 3 or time.time() > end:
                sub[:] = []
            sub[:] = [s for s in sub if not s.startswith((".", "$"))]
            for f in files:
                if f.lower().endswith(IMAGES):
                    with contextlib.suppress(OSError):
                        found.append((os.path.getmtime(os.path.join(d, f)), os.path.join(d, f)))
    found.sort(reverse=True)
    junk = {"the", "a", "my", "image", "images", "photo", "photos", "picture", "pictures", "pic", "file", "some", "any", "latest", "last", "newest", "recent", "this", "that", "of", "one"}
    words = [w for w in re.findall(r"[a-z0-9]+", os.path.splitext(name)[0].casefold() if name.lower().endswith(IMAGES) else name.casefold()) if w not in junk]
    if not words:
        return Path(found[0][1]) if found else None
    score = lambda p: sum(w in re.sub(r"[^a-z0-9]+", " ", os.path.basename(p).casefold()) for w in words)
    best = max((score(p) for _, p in found), default=0)
    return Path(next(p for _, p in found if score(p) == best)) if best >= max(1, len(words) / 2) else None


def edit_copy(path):
    """makes "name edited.png" in the edited folder on the pen drive"""
    from PIL import Image, ImageOps
    d = BASE / "edited"; d.mkdir(exist_ok=True)
    stem = re.sub(r"[^\w \-]+", " ", path.stem).strip()[:60] or "picture"
    n, to = 1, d / f"{stem} edited.png"
    while to.exists():
        n += 1; to = d / f"{stem} edited {n}.png"
    try:
        with Image.open(path) as im:
            ImageOps.exif_transpose(im).convert("RGBA" if "A" in im.getbands() else "RGB").save(to)
    except Exception:
        to = to.with_suffix(path.suffix); shutil.copy2(path, to)
    return to


# ------------------------------------------------------------------ "move the arrow to the left", "right click"
_A = r"(?:mouse arrow|mouse pointer|mouse cursor|arrow|mouse|cursor|pointer)"
SPOTS = {"middle": (.5, .5), "center": (.5, .5), "centre": (.5, .5), "top left": (.04, .05), "top right": (.96, .05), "bottom left": (.04, .9), "bottom right": (.96, .9),
         "left side": (.05, .5), "right side": (.95, .5), "top": (.5, .05), "bottom": (.5, .9)}


def match(t):
    """t is already cleaned by jarvis_power.clean. (what, value) or None"""
    m = re.fullmatch(r"(?:move|take|bring|push|put|shift|slide) (?:the |my |your )?" + _A + r"(?: to the| towards the| to)? (up|down|left|right)(?:wards?)?(?: by)?(?: (a little|a bit|little|a lot|more|further|\d{1,4}))?(?: more| further)?(?: pixels?| bit)?", t)
    if m:
        far = {"a little": 80, "a bit": 80, "little": 80, "a lot": 600}.get(m.group(2)) or (int(m.group(2)) if (m.group(2) or "").isdigit() else 220)
        return "by", (m.group(1), far)
    m = re.fullmatch(r"(?:move|take|bring|push|put|shift|slide|keep) (?:the |my |your )?" + _A + r" (?:to|on|onto|over|at|in|into|near) (?:the )?(.{2,60})", t)
    if m:
        w = re.sub(r"( corner| edge)?( of)?( the| my)?( screen| laptop)?$", "", m.group(1)).strip()
        return ("spot", w) if w in SPOTS else ("to", (m.group(1), "", 0))
    m = re.fullmatch(r"(?:(left|right|double|middle|single) )?(?:click|clicked)(?: (?:here|there|it|that|now|once))?(?: with the " + _A + r")?", t)
    if m:
        return "click", m.group(1) or "left"
    m = re.fullmatch(r"(right|double) click (?:on |at )?(?:the )?(.{2,60})", t)
    if m:
        return "to", (m.group(2), m.group(1), 1)
    if re.fullmatch(r"(?:where is|where's|find|show|show me) (?:the |my )?" + _A, t):
        return "find", ""
    return None


def act(what, value, say):
    import jarvis_screen as SCREEN, jarvis_power as POWER
    if POWER._guest():
        say("Sorry, only my owner can use the arrow."); return "arrow: guest"
    x, y = where(); w, h = screen()
    if what == "by":
        d, n = value
        dx, dy = {"up": (0, -n), "down": (0, n), "left": (-n, 0), "right": (n, 0)}[d]
        glide(min(w - 2, max(1, x + dx)), min(h - 2, max(1, y + dy))); say("Okay."); return f"arrow {d} {n}"
    if what == "spot":
        glide(SPOTS[value][0] * w, SPOTS[value][1] * h); say("Okay."); return "arrow to " + value
    if what == "find":
        for k in range(13):
            a = k * math.pi / 3; glide(w / 2 + 90 * math.cos(a), h / 2 + 90 * math.sin(a), secs=.4 if k == 0 else .1)
        say("The arrow is here, in the middle of the screen."); return "arrow shown"
    if what == "to":
        name, kind, _ = value
        hwnd, title, _exe = SCREEN.front_window()
        it, _s = SCREEN.best_match(name, SCREEN.list_items(hwnd) if hwnd else [], 0.75)
        if not it:
            say(f"I can't see {name} on this window."); return "arrow: not found " + name
        if kind and kind != "right" and SCREEN.CARE and it.get("t") not in ("ListItem", "TreeItem", "DataItem") and not SCREEN.CARE(it["n"]):
            raise SCREEN.Refused(it["n"])
        SCREEN.focus(hwnd); time.sleep(.1); glide(it["x"], it["y"])
        if kind:
            click("right" if kind == "right" else "left", 2 if kind == "double" else 1)
        say(("Clicked " if kind else "The arrow is on ") + it["n"][:60] + "."); return f"arrow {kind or 'on'} {it['n'][:60]}"
    # a click where the arrow is: first look what is under it
    if value != "right":
        import jarvis_agent as AGENT
        eyes = AGENT.Eyes()
        try:
            r = eyes.call(op="at", x=x, y=y)
        finally:
            eyes.close()
        exe = SCREEN._exe(top_at(x, y))
        if exe in AGENT.BLOCKED_EXE:
            say("I don't click inside command or system windows."); return "arrow: blocked"
        name = str(r.get("n") or "")
        if name and SCREEN.CARE and r.get("t") not in ("ListItem", "TreeItem", "DataItem", "Document", "Pane", "Window") and not SCREEN.CARE(name[:40]):
            raise SCREEN.Refused(name)
    click({"right": "right", "middle": "middle"}.get(value, "left"), 2 if value == "double" else 1)
    say("Clicked."); return "arrow click " + value
