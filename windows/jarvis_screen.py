"""SCREEN_PATCH: JARVIS sees the screen live (no extra packages).
- front_window(): the window you are using (skips JARVIS's own dashboard / pet).
- explorer_folder(hwnd): the folder shown in that File Explorer window.
- find_and_click(hwnd, name): finds a button / link / list item by its name with Windows UI Automation and clicks it.
"""
import ctypes, difflib, json, os, re, subprocess, time
from ctypes import wintypes

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
_NOWIN = 0x08000000
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]
user32.GetWindow.restype = wintypes.HWND
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.IsIconic.argtypes = [wintypes.HWND]

JARVIS_WORDS = ("j.a.r.v.i.s",)              # only the dashboard's own title (a folder named JARVIS is fine)


def _title(h):
    n = user32.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(h, b, n + 1)
    return b.value


def _exe(h):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    hp = kernel32.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not hp:
        return ""
    try:
        b = ctypes.create_unicode_buffer(520); size = wintypes.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(hp, 0, b, ctypes.byref(size)):
            return os.path.basename(b.value).lower()
    finally:
        kernel32.CloseHandle(hp)
    return ""


SKIP_EXE = ("textinputhost.exe", "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe",
            "lockapp.exe", "searchapp.exe", "widgets.exe", "shellhost.exe", "systray.exe")


def _cloaked(h):
    """True for windows Windows keeps hidden (suspended apps, other desktops)."""
    v = ctypes.c_int(0)
    try:
        ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(h), 14, ctypes.byref(v), 4)
    except Exception:
        return False
    return bool(v.value)


def _is_jarvis(h, title, exe):
    t = title.lower()
    return exe.startswith(("python", "pythonw")) or any(w in t for w in JARVIS_WORDS) \
        or (exe == "msedgewebview2.exe")


def front_window():
    """(hwnd, title, exe) of the window the user is working in, skipping JARVIS's own windows."""
    h = user32.GetForegroundWindow()
    seen = 0
    while h and seen < 400:
        seen += 1
        if user32.IsWindowVisible(h) and not user32.IsIconic(h):
            title = _title(h)
            if title.strip() and title not in ("Program Manager",):
                exe = _exe(h)
                if exe not in SKIP_EXE and not _cloaked(h) and not _is_jarvis(h, title, exe):
                    return int(h), title, exe
        h = user32.GetWindow(h, 2)                                # GW_HWNDNEXT: next window below in z-order
    return 0, "", ""


def kind_of(title, exe):
    if exe == "systemsettings.exe" or (exe == "applicationframehost.exe" and title.strip() == "Settings"):
        return "settings"
    if exe == "explorer.exe":
        return "explorer"
    if exe in ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"):
        return "browser"
    return "app"


def _ps(script, timeout=6):
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                           capture_output=True, text=True, timeout=timeout, creationflags=_NOWIN,
                           encoding="utf-8", errors="replace")
        return r.stdout.strip()
    except Exception:
        return ""


def explorer_folder(hwnd):
    out = _ps("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
              "(New-Object -ComObject Shell.Application).Windows()|?{$_.HWND -eq %d}|select -First 1|"
              "%%{try{$_.Document.Folder.Self.Path}catch{}}" % hwnd)
    return out.splitlines()[0].strip() if out else ""


def focus(hwnd):
    try:
        user32.keybd_event(0x12, 0, 0, 0); user32.keybd_event(0x12, 0, 2, 0)   # Alt tap lets us take focus
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def alt_left(hwnd):
    focus(hwnd); time.sleep(0.15)
    user32.keybd_event(0x12, 0, 0, 0); user32.keybd_event(0x25, 0, 0, 0)
    user32.keybd_event(0x25, 0, 2, 0); user32.keybd_event(0x12, 0, 2, 0)


_LIST = r'''
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$A=[Windows.Automation.AutomationElement]; $C=[Windows.Automation.ControlType]
$root=$A::FromHandle([IntPtr]%d)
$types=@($C::Button,$C::ListItem,$C::Hyperlink,$C::TreeItem,$C::MenuItem,$C::TabItem,$C::CheckBox,$C::RadioButton,$C::Text,$C::Group,$C::DataItem,$C::SplitButton)
$conds=$types|%%{New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty,$_)}
$cond=New-Object Windows.Automation.OrCondition($conds)
$out=New-Object Collections.ArrayList
foreach($e in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$cond)){
  try{ $n=$e.Current.Name; if(-not $n -or $n.Length -gt 80 -or $e.Current.IsOffscreen){continue}
    $r=$e.Current.BoundingRectangle; if($r.Width -le 0){continue}
    [void]$out.Add(@{n=$n;t=$e.Current.ControlType.ProgrammaticName.Replace('ControlType.','');x=[int]($r.X+$r.Width/2);y=[int]($r.Y+$r.Height/2)})
    if($out.Count -ge 400){break} }catch{} }
$out|ConvertTo-Json -Compress
'''


def list_items(hwnd):
    out = _ps(_LIST % hwnd, timeout=8)
    try:
        data = json.loads(out) if out else []
    except ValueError:
        return []
    return [data] if isinstance(data, dict) else data


def _norm(s):
    return re.sub(r"[^a-z0-9 ]", " ", str(s).casefold()).split()


def best_match(name, items, cutoff=0.8):
    """Pick the element whose name best fits what was said. Returns (item, score) or (None, 0)."""
    want = " ".join(_norm(name))
    if not want:
        return None, 0
    best, score = None, 0.0
    order = {"ListItem": 0, "Hyperlink": 0, "Button": 1, "TreeItem": 1, "TabItem": 1, "MenuItem": 1,
             "CheckBox": 2, "RadioButton": 2, "SplitButton": 2, "DataItem": 2, "Group": 3, "Text": 4}
    for it in items:
        got = " ".join(_norm(it.get("n", "")))
        if not got:
            continue
        if got == want:
            s = 1.0
        elif re.search(r"\b" + re.escape(want) + r"\b", got) and len(want) >= 3:
            s = 0.9 - min(0.08, (len(got) - len(want)) / 400)
        else:
            s = difflib.SequenceMatcher(None, want, got).ratio()
        s -= order.get(it.get("t"), 3) * 0.004                     # prefer real clickable things on ties
        if s > score:
            best, score = it, s
    return (best, score) if score >= cutoff else (None, score)


def click_at(x, y):
    """UI Automation gives real screen pixels; use real pixels for this click only (screen scaling safe)."""
    old = None
    try:
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        old = user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))     # per-monitor aware v2, this thread only
    except Exception:
        pass
    try:
        import jarvis_arrow; jarvis_arrow.glide(x, y)          # ARROW_PATCH: the owner can follow the arrow
        user32.SetCursorPos(int(x), int(y))
        user32.mouse_event(0x2, 0, 0, 0, 0); user32.mouse_event(0x4, 0, 0, 0, 0)
    finally:
        if old:
            user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(old))


class Refused(Exception):
    """AGENT_PATCH: the owner did not allow this press"""


CARE = None              # AGENT_PATCH: the main program puts its check for risky buttons here


def find_and_click(hwnd, name, cutoff=0.8):
    """Finds `name` on the window and clicks it. Returns the clicked element's name, or None."""
    items = list_items(hwnd)
    it, score = best_match(name, items, cutoff)
    if not it:
        return None
    if CARE and it.get("t") not in ("ListItem", "TreeItem", "DataItem") and not CARE(it["n"]):      # AGENT_PATCH
        raise Refused(it["n"])
    focus(hwnd); time.sleep(0.1)
    click_at(it["x"], it["y"])
    return it["n"]
