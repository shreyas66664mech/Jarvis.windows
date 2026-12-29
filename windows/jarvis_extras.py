"""Extra JARVIS skills: reminders & timers, memory notes, open any app, PC controls.
Everything is saved next to this file (on the pen drive)."""
import ctypes
import datetime
import json
import re
import subprocess
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
REMINDERS = BASE / "reminders.json"
NOTES = BASE / "notes.json"
NO_WINDOW = 0x08000000
_LOCK = threading.Lock()


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(path, data):
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


# ---------------- reminders & timers ----------------
def parse_when(text):
    """'600' (seconds), '18:30', '6:30 pm', '2026-12-25 09:00' -> epoch seconds, or None."""
    t = str(text or "").strip().lower()
    now = datetime.datetime.now()
    if re.fullmatch(r"\d+(\.\d+)?", t):
        return time.time() + float(t)
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})[ t](\d{1,2}):(\d{2})", t)
    if m:
        d = datetime.datetime.strptime(m.group(1), "%Y-%m-%d").replace(hour=int(m.group(2)), minute=int(m.group(3)))
        return d.timestamp()
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", t)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if m.group(3) == "pm" and h < 12:
            h += 12
        if m.group(3) == "am" and h == 12:
            h = 0
        if h > 23 or mi > 59:
            return None
        d = now.replace(hour=h, minute=mi, second=0, microsecond=0)
        if d <= now:
            d += datetime.timedelta(days=1)
        return d.timestamp()
    return None


def add_reminder(text, when, kind="reminder"):
    due = parse_when(when)
    if due is None:
        return None
    with _LOCK:
        items = _load(REMINDERS)
        items.append({"text": str(text or "").strip() or "your reminder", "due": due, "kind": kind})
        _save(REMINDERS, items)
    return due


def list_reminders():
    items = sorted(_load(REMINDERS), key=lambda r: r["due"])
    return [r for r in items if r["due"] > time.time() - 60]


def clear_reminders():
    with _LOCK:
        _save(REMINDERS, [])


def describe_due(due):
    left = due - time.time()
    if left < 3600:
        m = max(1, round(left / 60))
        return f"in {m} minute{'s' if m != 1 else ''}"
    d = datetime.datetime.fromtimestamp(due)
    day = "today" if d.date() == datetime.date.today() else "tomorrow" \
        if d.date() == datetime.date.today() + datetime.timedelta(days=1) else d.strftime("on %A %d %B")
    return f"{day} at {d.strftime('%I:%M %p').lstrip('0')}"


def start_reminder_thread(on_due, log=print):
    def loop():
        while True:
            try:
                now = time.time()
                with _LOCK:
                    items = _load(REMINDERS)
                    due = [r for r in items if r["due"] <= now]
                    if due:
                        _save(REMINDERS, [r for r in items if r["due"] > now])
                for r in due:
                    if now - r["due"] < 6 * 3600:      # skip very old ones (PC was off)
                        on_due(r)
            except Exception as error:
                log("DIAG: reminder thread: " + repr(error))
            time.sleep(1)
    threading.Thread(target=loop, daemon=True, name="JARVIS-Reminders").start()


# ---------------- memory notes ----------------
def add_note(text):
    text = str(text or "").strip()
    if not text:
        return False
    with _LOCK:
        notes = _load(NOTES)
        notes.append({"text": text, "time": datetime.datetime.now().strftime("%d %b %Y %I:%M %p")})
        _save(NOTES, notes[-100:])
    return True


def notes_text():
    notes = _load(NOTES)
    return "\n".join(f"- {n['text']} (saved {n['time']})" for n in notes[-40:])


def forget_notes():
    with _LOCK:
        _save(NOTES, [])


# ---------------- open any installed app ----------------
def open_any_app(name):
    """Find an installed app in the Start menu by name and open it. Returns its real name or ''."""
    name = re.sub(r"[^\w .+-]", "", str(name or "")).strip()
    if not name:
        return ""
    import jarvis_fast                                  # FAST_V1: the list is already in memory
    fast = jarvis_fast.open_app(name)
    if fast:
        return fast
    ps = ("$a = Get-StartApps | Where-Object { $_.Name -like '*%s*' } | Sort-Object { $_.Name.Length } | Select-Object -First 1; "
          "if ($a) { Start-Process ('shell:AppsFolder\\' + $a.AppID); $a.Name }") % name.replace("'", "")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                             timeout=15, creationflags=NO_WINDOW).stdout.strip()
        return out.splitlines()[-1] if out else ""
    except Exception:
        return ""


# ---------------- PC controls ----------------
class _Power(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte), ("BatteryLifePercent", ctypes.c_byte),
                ("SystemStatusFlag", ctypes.c_byte), ("BatteryLifeTime", ctypes.c_ulong), ("BatteryFullLifeTime", ctypes.c_ulong)]


def battery_text():
    s = _Power()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)):
        return "I could not read the battery."
    pct = s.BatteryLifePercent & 0xFF
    if pct == 255:
        return "This computer has no battery. It is running on mains power."
    plug = "and charging" if s.ACLineStatus == 1 else "on battery"
    return f"Battery is at {pct} percent, {plug}."


def lock_pc():
    ctypes.windll.user32.LockWorkStation()


def change_brightness(step):
    ps = ("$m = Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness -ErrorAction Stop | Select-Object -First 1; "
          "$v = [Math]::Max(0,[Math]::Min(100,$m.CurrentBrightness + (%d))); "
          "Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | "
          "Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{Timeout=1;Brightness=[byte]$v} | Out-Null; $v") % step
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                             timeout=15, creationflags=NO_WINDOW).stdout.strip()
        return int(out.splitlines()[-1]) if out else None
    except Exception:
        return None


def power_off(restart=False):
    subprocess.Popen(["shutdown", "/r" if restart else "/s", "/t", "15"], creationflags=NO_WINDOW)
