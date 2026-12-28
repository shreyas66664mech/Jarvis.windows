"""AD_SKIP_PATCH: skip YouTube ads.
- Voice: "skip ad", "skip the ad", "skip ads", "skip this ad" -> clicks YouTube's Skip button (waits up to 20 s for it).
- Automatic: after JARVIS opens a YouTube video, it watches for 3 minutes and presses Skip whenever it appears.
Uses Windows UI Automation (the browser's accessibility tree), so it works even if the browser is behind other windows.
"""
import ctypes, json, re, subprocess, threading, time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
_ENUM = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
_NOWIN = 0x08000000
SKIP_RE = re.compile(r"^(ok(ay)?\s+|please\s+|jarvis\s+|hey jarvis\s+)*(skip|skip (the |this |that )?(ad|ads|advert|advertisement)|"
                     r"close (the |this )?ad)(\s+(please|now|jarvis))*$")

_FIND = r'''
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$A=[Windows.Automation.AutomationElement]
$root=$A::FromHandle([IntPtr]%d)
$c=New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty,[Windows.Automation.ControlType]::Button)
foreach($e in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$c)){
  try{ $n=$e.Current.Name
    if($n -match '^\s*skip( ad| ads)?\s*$' -and -not $e.Current.IsOffscreen){
      try{ $e.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke(); 'INVOKED'; exit }catch{}
      $r=$e.Current.BoundingRectangle; "CLICK {0} {1}" -f [int]($r.X+$r.Width/2),[int]($r.Y+$r.Height/2); exit } }catch{} }
'NONE'
'''


def _title(h):
    b = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(h, b, 512)
    return b.value


def youtube_windows():
    out = []

    def cb(h, _):
        if user32.IsWindowVisible(h) and "youtube" in _title(h).lower():
            out.append(h)
        return True
    user32.EnumWindows(_ENUM(cb), 0)
    return out


def _click(x, y):
    try:
        user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass
    user32.SetCursorPos(int(x), int(y))
    user32.mouse_event(0x2, 0, 0, 0, 0); user32.mouse_event(0x4, 0, 0, 0, 0)


def try_skip():
    """One look at every YouTube window. True if a Skip button was pressed."""
    for h in youtube_windows():
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command", _FIND % h], capture_output=True,
                                 text=True, timeout=8, creationflags=_NOWIN, encoding="utf-8").stdout.strip()
        except Exception:
            continue
        if out.startswith("INVOKED"):
            return True
        m = re.match(r"CLICK (-?\d+) (-?\d+)", out)
        if m:
            _click(int(m.group(1)), int(m.group(2)))
            return True
    return False


def is_skip_command(text):
    t = re.sub(r"[^a-z ]", " ", str(text or "").casefold())
    return bool(SKIP_RE.match(" ".join(t.split())))


def skip_when_ready(say=None, wait=20):
    """Voice command: press Skip now, or as soon as it appears (YouTube shows it after ~5 s)."""
    say = say or (lambda m: None)
    if not youtube_windows():
        say("I can't see YouTube open."); return "no youtube"
    if try_skip():
        say("Ad skipped."); return "ad skipped"
    say("Okay, I'll skip it as soon as the button comes.")

    def wait_loop():
        end = time.time() + wait
        while time.time() < end:
            time.sleep(1.0)
            if try_skip():
                say("Ad skipped."); return
        say("This ad can't be skipped. It will finish soon.")
    threading.Thread(target=wait_loop, daemon=True).start()
    return "waiting to skip ad"


_AUTO = {"until": 0.0}


def auto_skip(secs=180):
    """After JARVIS opens a YouTube video: quietly press Skip whenever it appears."""
    start = _AUTO["until"] < time.time()
    _AUTO["until"] = time.time() + secs
    if not start:
        return                                    # a watcher is already running; it just runs longer now

    def loop():
        time.sleep(3)
        while time.time() < _AUTO["until"]:
            try:
                if try_skip():
                    time.sleep(4)                 # next ad (if any) needs a moment
                    continue
            except Exception:
                pass
            time.sleep(1.5)
    threading.Thread(target=loop, daemon=True).start()
