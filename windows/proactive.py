"""JARVIS PROACTIVE: watches system health, charger, disk, routines - and speaks up by itself.
Also builds the daily briefing."""
import ctypes
import datetime
import json
import shutil
import threading
import time
import urllib.request

import memory_db as M

k32 = ctypes.windll.kernel32


class _MEM(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


class _PWR(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte), ("BatteryLifePercent", ctypes.c_byte),
                ("SystemStatusFlag", ctypes.c_byte), ("BatteryLifeTime", ctypes.c_ulong),
                ("BatteryFullLifeTime", ctypes.c_ulong)]


def _ft(f):
    return f.dwHighDateTime << 32 | f.dwLowDateTime


class _FT(ctypes.Structure):
    _fields_ = [("dwLowDateTime", ctypes.c_ulong), ("dwHighDateTime", ctypes.c_ulong)]


_last_cpu = [None]


def cpu_percent():
    i, k, u = _FT(), _FT(), _FT()
    k32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
    now = (_ft(i), _ft(k), _ft(u))
    prev, _last_cpu[0] = _last_cpu[0], now
    if not prev:
        return 0.0
    idle, kern, user = (now[0] - prev[0]), (now[1] - prev[1]), (now[2] - prev[2])
    total = kern + user
    return round(max(0.0, min(100.0, (total - idle) * 100.0 / total)), 1) if total else 0.0


def ram_percent():
    m = _MEM()
    m.dwLength = ctypes.sizeof(_MEM)
    k32.GlobalMemoryStatusEx(ctypes.byref(m))
    return float(m.dwMemoryLoad)


def power():
    p = _PWR()
    k32.GetSystemPowerStatus(ctypes.byref(p))
    pct = p.BatteryLifePercent & 0xFF
    return (None if pct == 255 else pct), p.ACLineStatus == 1


def disk_free_gb(drive="C:\\"):
    try:
        return round(shutil.disk_usage(drive).free / 1e9, 2)
    except Exception:
        return None


def health_text():
    cpu_percent(); time.sleep(0.5)
    cpu, ram = cpu_percent(), ram_percent()
    bat, plug = power()
    disk = disk_free_gb()
    parts = [f"CPU is at {cpu:.0f} percent", f"memory at {ram:.0f} percent"]
    if bat is not None:
        parts.append(f"battery {bat} percent{' and charging' if plug else ''}")
    if disk is not None:
        parts.append(f"{disk:.1f} gigabytes free on drive C" if disk >= 1 else
                     f"only {disk * 1000:.0f} megabytes free on drive C, which is too low")
    s = M.stat_summary(24)
    tail = f" Over the last day, CPU averaged {s['a']:.0f} percent, peaking at {s['mx']:.0f}." if s and s["n"] > 5 else ""
    return "Right now, " + ", ".join(parts) + "." + tail


# ---------------- weather (no key needed) ----------------
WMO = {0: "clear sky", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy", 51: "light drizzle",
       53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain", 71: "light snow", 73: "snow",
       75: "heavy snow", 80: "rain showers", 81: "rain showers", 82: "heavy showers", 95: "thunderstorms",
       96: "thunderstorms", 99: "thunderstorms"}


def _get(url, timeout=6):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=timeout).read()


def weather_text():
    try:
        g = json.loads(_get("https://get.geojs.io/v1/ip/geo.json", 2))
        url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s&current=temperature_2m,weather_code"
               "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=auto&forecast_days=1"
               % (g["latitude"], g["longitude"]))
        w = json.loads(_get(url, 2.5))                 # FAST_V1: the greeting does not wait for the weather
        cur, day = w["current"], w["daily"]
        rain = day.get("precipitation_probability_max", [0])[0] or 0
        return (f"In {g.get('city', 'your area')} it is {cur["temperature_2m"]:.0f} degrees, "
                f"{WMO.get(cur['weather_code'], 'mixed weather')}, today between {day['temperature_2m_min'][0]:.0f} "
                f"and {day['temperature_2m_max'][0]:.0f} degrees" + (f", with a {rain} percent chance of rain." if rain >= 30 else "."))
    except Exception:
        return ""


# ---------------- briefing ----------------
def briefing_text(name=None, reminders=None):
    if name is None:                                 # NAMES_PATCH
        import jarvis_names
        name = jarvis_names.owner()
    now = datetime.datetime.now()
    hello = "Good morning" if now.hour < 12 else "Good afternoon" if now.hour < 17 else "Good evening"
    out = [f"{hello}, {name}. It is {now:%A, %d %B}, {now:%I:%M %p}".replace(" 0", " ") + "."]
    w = weather_text()
    if w:
        out.append(w)
    bat, plug = power()
    disk = disk_free_gb()
    sys_bits = []
    if bat is not None:
        sys_bits.append(f"battery is at {bat} percent" + (" and charging" if plug else ""))
    if disk is not None and disk < 2:
        sys_bits.append(f"drive C is almost full, only {disk * 1000:.0f} megabytes free" if disk < 1 else
                        f"drive C has only {disk:.1f} gigabytes free")
    if sys_bits:
        out.append("Your " + " and ".join(sys_bits) + ".")
    if reminders:
        today = [r for r in reminders if datetime.datetime.fromtimestamp(r["due"]).date() == now.date()]
        if today:
            out.append(f"You have {len(today)} reminder{'s' if len(today) > 1 else ''} today: " +
                       ", ".join(f"{r['text']} at {datetime.datetime.fromtimestamp(r['due']):%I:%M %p}".replace(" 0", " ")
                                 for r in today[:4]) + ".")
    dl = M.upcoming_deadlines(7)
    if dl:
        out.append("Upcoming deadlines: " + "; ".join(
            f"{d['title']} {_when(d['due'])}" for d in dl[:4]) + ".")
    rt = [r for r in M.routines()]
    if rt:
        out.append("Routines today: " + ", ".join(f"{r['workflow']} at {r['at']}" for r in rt[:4]) + ".")
    act = M.last_activity(1)
    if act:
        a = act[0]
        out.append(f"Last time, you asked me to {a['heard']}.")
    return " ".join(out)


def _when(ts):
    d = datetime.datetime.fromtimestamp(ts)
    days = (d.date() - datetime.date.today()).days
    day = "today" if days == 0 else "tomorrow" if days == 1 else f"on {d:%A}"
    return f"{day} at {d:%I:%M %p}".replace(" 0", " ")


# ---------------- the watcher ----------------
class Watcher:
    def __init__(self, alert, run_workflow, log=print, is_guest=lambda: False):
        self.alert, self.run_workflow, self.log, self.is_guest = alert, run_workflow, log, is_guest
        self.cool = {}
        self.cpu_hist, self.ram_hist = [], []
        self.last_plug = None
        self.bat_warned = set()

    def _once(self, key, every):
        now = time.time()
        if now - self.cool.get(key, 0) < every:
            return False
        self.cool[key] = now
        return True

    def start(self):
        threading.Thread(target=self._loop, daemon=True, name="JARVIS-Watcher").start()

    def _loop(self):
        cpu_percent()
        tick = 0
        while True:
            time.sleep(10)
            tick += 1
            try:
                self._check(tick)
            except Exception as error:
                self.log("DIAG: watcher: " + repr(error))

    def _check(self, tick):
        cpu, ram = cpu_percent(), ram_percent()
        bat, plug = power()
        self.cpu_hist = (self.cpu_hist + [cpu])[-12:]       # last 2 minutes
        self.ram_hist = (self.ram_hist + [ram])[-6:]        # last 1 minute
        if tick % 6 == 0:
            M.add_stat(cpu, ram, -1 if bat is None else bat, plug, disk_free_gb() or -1)
        if len(self.cpu_hist) == 12 and min(self.cpu_hist) > 90 and self._once("cpu", 1200):
            self.alert("Warning. Your CPU has been above 90 percent for two minutes. Something heavy is running.")
        if len(self.ram_hist) == 6 and min(self.ram_hist) > 92 and self._once("ram", 1200):
            self.alert(f"Warning. Memory is {ram:.0f} percent full. Close some apps or tabs to keep things fast.")
        if bat is not None:
            if self.last_plug is not None and plug != self.last_plug:
                self.alert(f"Charger connected. Battery at {bat} percent." if plug else
                           f"Charger unplugged. You are on battery now, at {bat} percent.")
                if plug:
                    self.bat_warned.clear()
            self.last_plug = plug
            if not plug:
                for level in (5, 10, 20):
                    if bat <= level and level not in self.bat_warned:
                        self.bat_warned.update(l for l in (5, 10, 20) if l >= level)
                        self.alert(f"Battery is low, {bat} percent. Please plug in the charger."
                                   if level > 5 else f"Battery critical, {bat} percent. Plug in now or save your work.")
                        break
        if tick % 6 == 1:
            disk = disk_free_gb()
            if disk is not None and disk < 1 and self._once("disk", 2 * 3600):
                self.alert(f"Drive C is almost full, only {disk * 1000:.0f} megabytes left. "
                           "Windows may become slow. Please free some space.")
            self._routines()

    def _routines(self):
        now = datetime.datetime.now()
        today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
        for r in M.routines():
            if r["last_run"] != today and r["at"] <= hm and self._due_today(r["days"], now) \
                    and (now - now.replace(hour=int(r["at"][:2]), minute=int(r["at"][3:5]))).total_seconds() < 1800:
                M.mark_routine(r["id"], today)
                self.log(f"DIAG: routine {r['workflow']} at {r['at']}")
                self.run_workflow(r["workflow"])

    @staticmethod
    def _due_today(days, now):
        d = (days or "daily").lower()
        if d == "daily":
            return True
        if d == "weekdays":
            return now.weekday() < 5
        if d == "weekends":
            return now.weekday() >= 5
        return now.strftime("%a").lower()[:3] in d
