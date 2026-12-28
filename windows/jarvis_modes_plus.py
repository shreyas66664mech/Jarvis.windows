"""MODES_PLUS_PATCH: helpful extras for everyone (owner's voice only for modes).
1. READ ALOUD  - "read this to me" / "read to me" / "read the screen" / "read this page"
                 reads the selected text (or the whole page/document in front) aloud.
                 "stop reading"  /  "continue reading"
2. EYE CARE MODE - "eye care mode on" / "eye care mode off"
                 every 20 min: look 20 feet away for 20 seconds (20-20-20 rule);
                 every 60 min: drink water and stretch.  Remembered after restart.
3. SCREEN TIME - "how long have I used the laptop today" / "screen time"
                 counts the minutes you were really active today (mouse/keyboard).
No clipboard is touched: text is read through Windows UI Automation.
"""
import ctypes, datetime, json, re, subprocess, sys, threading, time
from ctypes import wintypes
from pathlib import Path

STATE = Path(__file__).resolve().parent / "modes_plus.json"
_LOCK = threading.Lock()
READ = {"thread": None, "stop": False, "chunks": [], "pos": 0}
EYE = {"on": False, "token": 0}


# ------------------------------------------------------------------ helpers
def _main():
    return sys.modules.get("__main__")


def _say_default(msg):
    sp = getattr(_main(), "speak", None)
    (sp or print)(msg)


def _load():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(data):
    with _LOCK:
        try:
            STATE.write_text(json.dumps(data, indent=1), encoding="utf-8")
        except Exception:
            pass


def _from_typing():
    """True when the command came from the typed box (process_typed), not the owner's voice."""
    f = sys._getframe(1)
    while f:
        if f.f_code.co_name == "process_typed":
            return True
        f = f.f_back
    return False


def _clean(text):
    t = re.sub(r"[^a-z0-9' ]", " ", str(text or "").casefold())
    t = " ".join(t.split())
    for _ in range(3):
        t = re.sub(r"^(hey jarvis|jarvis|okay|ok|please|now|can you|could you)\s+", "", t)
    return re.sub(r"\s+(please|jarvis|now)$", "", t)


# ------------------------------------------------------------------ 1. read aloud
_TEXT_PS = r'''
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$A=[Windows.Automation.AutomationElement]; $TP=[Windows.Automation.TextPattern]::Pattern
function T($e){ try{ $p=$e.GetCurrentPattern($TP) }catch{ return $null }
  $s=($p.GetSelection()|%{$_.GetText(20000)}) -join ' '
  if($s.Trim().Length -gt 1){ return 'SEL '+$s }
  return 'DOC '+$p.DocumentRange.GetText(20000) }
$f=$A::FocusedElement; $r=$null
if($f){ $r=T $f }
if(-not $r -or $r.Length -lt 8){
  $root=$A::FromHandle([IntPtr]__HWND__)
  $c=New-Object Windows.Automation.PropertyCondition($A::IsTextPatternAvailableProperty,$true)
  foreach($e in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$c)){ $x=T $e; if($x -and $x.Length -gt $r.Length){ $r=$x }; if($r.Length -gt 400){break} } }
if(-not $r -or $r.Length -lt 8){
  $root=$A::FromHandle([IntPtr]__HWND__)
  $c=New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty,[Windows.Automation.ControlType]::Text)
  $r='DOC '+(($root.FindAll([Windows.Automation.TreeScope]::Descendants,$c)|%{$_.Current.Name}|?{$_ -and $_.Length -gt 2}|select -First 300) -join '. ') }
$r
'''


def screen_text():
    """(kind, text) of the window in front: kind 'SEL' (selected text) or 'DOC' (whole page)."""
    import jarvis_screen as SCR
    h, title, exe = SCR.front_window()
    if not h:
        return "", ""
    out = SCR._ps(_TEXT_PS.replace("__HWND__", str(int(h))), timeout=10)
    kind, _, txt = out.partition(" ")
    txt = " ".join(txt.replace("\ufffc", " ").replace("\u200b", "").split())
    return (kind if kind in ("SEL", "DOC") else "DOC"), txt[:15000]


def _chunks(text, size=320):
    parts, cur = [], ""
    for s in re.split(r"(?<=[.!?])\s+", text):
        if len(cur) + len(s) > size and cur:
            parts.append(cur.strip()); cur = ""
        cur += s + " "
        while len(cur) > size * 2:                       # very long sentence without full stops
            parts.append(cur[:size]); cur = cur[size:]
    if cur.strip():
        parts.append(cur.strip())
    return parts


def _reader(say):
    while not READ["stop"] and READ["pos"] < len(READ["chunks"]):
        say(READ["chunks"][READ["pos"]])
        if READ["stop"]:
            break
        READ["pos"] += 1
    if not READ["stop"] and READ["pos"] >= len(READ["chunks"]):
        READ["chunks"], READ["pos"] = [], 0


def _start_reading(say):
    READ["stop"] = False
    READ["thread"] = threading.Thread(target=_reader, args=(say,), daemon=True)
    READ["thread"].start()


def stop_reading():
    if not (READ["thread"] and READ["thread"].is_alive()):
        return False
    READ["stop"] = True
    cancel = getattr(_main(), "_SPEECH_CANCEL", None)
    if cancel is not None:
        cancel.set()
    READ["thread"].join(timeout=3)
    if cancel is not None:
        cancel.clear()
    return True


def reading(t, say):
    if re.fullmatch(r"(stop|pause|enough|stop it|quiet)( reading| it)?|stop reading( it| this)?", t):
        if stop_reading():
            say("Okay, stopped. Say continue reading to go on."); return "read: stopped"
        return None                                   # nothing being read: "stop" means what it meant before
    if re.fullmatch(r"(continue|resume|go on|keep) reading|continue|resume", t):
        if READ["chunks"] and READ["pos"] < len(READ["chunks"]):
            _start_reading(say); return "read: continue"
        if "reading" in t:
            say("There is nothing left to read."); return "read: nothing"
        return None
    if re.fullmatch(r"read (this|it|that)( out)?( to me| for me| aloud| out loud)?|read to me|read (this |the )?(page|screen|document|article|text|selection|selected text)( to me| aloud)?|read aloud", t):
        stop_reading()
        kind, txt = screen_text()
        if len(txt) < 3:
            say("I can't find any text to read here. Select the text, then say read this to me."); return "read: no text"
        READ["chunks"], READ["pos"] = _chunks(txt), 0
        n = len(READ["chunks"])
        say(("Reading the selected text." if kind == "SEL" else "Reading the page.")
            + (" Say stop reading any time." if n > 2 else ""))
        _start_reading(say)
        return f"read: {kind} {len(txt)} chars"
    return None


# ------------------------------------------------------------------ 2. eye care mode
EYE_TIPS = ["Eye break. Look at something far away for 20 seconds.",
            "Time to rest your eyes. Look out of the window for 20 seconds and blink a few times.",
            "Eye break. Look about 20 feet away for 20 seconds."]
WATER_TIPS = ["You have been working for an hour. Drink some water and stretch your back.",
              "Hydration check. Have a glass of water and roll your shoulders.",
              "One hour done. Stand up, stretch, and drink some water."]


def _idle_seconds():
    class LII(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]
    lii = LII(); lii.cbSize = ctypes.sizeof(LII)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0
    return (ctypes.windll.kernel32.GetTickCount() - lii.dwTime) / 1000.0


def _eye_loop(token, say):
    active = 0                                        # minutes of real use since the last break
    n = 0
    while EYE["on"] and EYE["token"] == token:
        time.sleep(60)
        if not (EYE["on"] and EYE["token"] == token):
            return
        if _idle_seconds() > 300:
            active = 0                                # away for 5+ min = the eyes already rested
            continue
        active += 1
        import jarvis_power as _P                              # POWER_PATCH: silent in quiet hours
        if _P.quiet_now():
            continue
        if active % 60 == 0:
            say(WATER_TIPS[n % 3]); n += 1
        elif active % 20 == 0:
            say(EYE_TIPS[n % 3]); n += 1


def set_eye(on, say, quiet=False):
    EYE["on"] = on
    EYE["token"] += 1
    d = _load(); d["eye_care"] = on; _save(d)
    if on:
        threading.Thread(target=_eye_loop, args=(EYE["token"], say), daemon=True).start()
    if not quiet:
        say("Eye care mode on. Every 20 minutes I will remind you to rest your eyes, and every hour to drink water."
            if on else "Eye care mode off.")


def eye_care(t, say):
    m = re.fullmatch(r"(?:(turn|switch) (on|off) )?(eye care|eyecare|eye break|eye rest|wellbeing|well being|health) mode(?: (on|off))?"
                     r"|(start|stop|enable|disable) (eye care|eye break|wellbeing|well being|health) mode", t)
    if not m:
        return None
    on = not re.search(r"\b(off|stop|disable)\b", t)
    if _from_typing():
        say("Sorry. Modes can only be changed by my owner's voice."); return "mode refused (typed)"
    set_eye(on, say)
    return "eye care mode " + ("on" if on else "off")


# ------------------------------------------------------------------ 3. screen time
def _usage_loop():
    while True:
        time.sleep(60)
        try:
            if _idle_seconds() < 120:
                d = _load()
                key = "used_" + datetime.date.today().isoformat()
                d[key] = d.get(key, 0) + 1
                for k in [k for k in d if k.startswith("used_") and k < "used_" + (datetime.date.today() - datetime.timedelta(days=8)).isoformat()]:
                    d.pop(k)
                _save(d)
        except Exception:
            pass


def _fmt(mins):
    h, m = divmod(int(mins), 60)
    return (f"{h} hour{'s' if h != 1 else ''} and {m} minute{'s' if m != 1 else ''}" if h else f"{m} minute{'s' if m != 1 else ''}")


def screen_time(t, say):
    if not re.search(r"\b(screen time|how long (have|did) i (used|use|been using|been on)|how much (time )?(have|did) i (used|use|spend|spent))\b", t):
        return None
    d = _load()
    today = d.get("used_" + datetime.date.today().isoformat(), 0)
    week = [d.get("used_" + (datetime.date.today() - datetime.timedelta(days=i)).isoformat(), 0) for i in range(1, 8)]
    days = [w for w in week if w]
    msg = f"Today you have used the laptop for about {_fmt(today)}."
    if days:
        msg += f" Your daily average this week is {_fmt(sum(days) / len(days))}."
    if today >= 240:
        msg += " That is a lot. Please take a proper break."
    say(msg)
    return f"screen time {today} min"


# ------------------------------------------------------------------ entry points
_STARTED = []


def resume():
    """Called once at JARVIS start: counts screen time, and turns eye care back on if it was on."""
    if _STARTED:
        return
    _STARTED.append(1)
    threading.Thread(target=_usage_loop, daemon=True).start()
    if _load().get("eye_care"):
        set_eye(True, _say_default, quiet=True)


def handle(text, say=None):
    say = say or _say_default
    resume()
    t = _clean(text)
    if not t:
        return None
    for fn in (reading, eye_care, screen_time):
        r = fn(t, say)
        if r:
            return r
    return None
