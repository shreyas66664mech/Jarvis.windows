"""JARVIS AUTOMATION: organize files, run your scripts, Windows settings, media,
custom workflows, and Gemini-written helper scripts (shown + confirmed before running).
Everything JARVIS creates or logs stays on the pen drive (next to this file)."""
import ctypes
import datetime
import difflib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
SCRIPTS = BASE / "scripts"
LOGS = BASE / "automation_log"
WORKFLOWS = BASE / "workflows.json"
PERMS = BASE / "permissions.json"
PYTHON = BASE / "python" / "python.exe"
NO_WINDOW = 0x08000000
for d in (SCRIPTS, LOGS):
    d.mkdir(exist_ok=True)


def _load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save(path, data):
    """CHECK_1228: written beside it first, so a pulled drive never leaves half a file; a damaged old file is kept aside"""
    path = Path(path)
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        pass
    except ValueError:
        os.replace(path, path.with_name(path.stem + "_damaged" + path.suffix))
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


# ---------------- permission per computer ----------------
def pc_name():
    return (os.environ.get("COMPUTERNAME") or socket.gethostname() or "PC").upper()


def automation_state():
    """'allowed', 'blocked' or 'ask' for this computer."""
    p = _load(PERMS, {})
    if pc_name() in p.get("automation_pcs", []):
        return "allowed"
    if pc_name() in p.get("automation_blocked", []):
        return "blocked"
    return "ask"


def set_automation(allowed):
    p = _load(PERMS, {})
    a, b = set(p.get("automation_pcs", [])), set(p.get("automation_blocked", []))
    (a.add if allowed else a.discard)(pc_name())
    (b.discard if allowed else b.add)(pc_name())
    p["automation_pcs"], p["automation_blocked"] = sorted(a), sorted(b)
    _save(PERMS, p)


# ---------------- folders ----------------
def known_folder(name):
    n = str(name or "").strip().strip('"')
    if n and (":" in n or n.startswith("\\\\")):
        return Path(n)
    home = Path.home()
    key = n.lower().rstrip("s") or "download"
    names = {"download": "Downloads", "desktop": "Desktop", "document": "Documents", "picture": "Pictures",
             "photo": "Pictures", "music": "Music", "video": "Videos"}
    sub = names.get(key)
    if not sub:
        return None
    for p in (home / sub, home / "OneDrive" / sub):
        if p.is_dir():
            return p
    return None


TYPES = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".heic", ".svg", ".ico", ".tif", ".tiff"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".flv", ".m4v"},
    "Music": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"},
    "Documents": {".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx", ".csv", ".ppt", ".pptx", ".md", ".epub"},
    "Archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".iso"},
    "Programs": {".exe", ".msi", ".apk", ".appx", ".msix"},
    "Code": {".py", ".js", ".html", ".css", ".java", ".c", ".cpp", ".h", ".json", ".ipynb", ".sh", ".bat", ".ps1", ".ts"},
}
SKIP = {".crdownload", ".part", ".tmp", ".partial", ".download", ".ini", ".lnk"}


def plan_organize(folder):
    moves = []
    for f in sorted(folder.iterdir()):
        if not f.is_file() or f.name.startswith(".") or f.suffix.lower() in SKIP:
            continue
        group = next((g for g, ext in TYPES.items() if f.suffix.lower() in ext), "Others")
        moves.append((f, folder / group / f.name))
    return moves


def organize(folder):
    moves = plan_organize(folder)
    done = []
    for src, dst in moves:
        dst.parent.mkdir(exist_ok=True)
        if dst.exists():
            dst = dst.with_name(f"{dst.stem} ({int(time.time())}){dst.suffix}")
        try:
            shutil.move(str(src), str(dst))
            done.append([str(src), str(dst)])
        except Exception:
            pass
    if done:
        _save(LOGS / f"organize_{time.strftime('%Y%m%d_%H%M%S')}.json", done)
    counts = {}
    for _, d in done:
        g = Path(d).parent.name
        counts[g] = counts.get(g, 0) + 1
    return len(done), counts


def undo_organize():
    logs = sorted(LOGS.glob("organize_*.json"))
    if not logs:
        return 0
    moved = 0
    for src, dst in reversed(_load(logs[-1], [])):
        try:
            if Path(dst).exists() and not Path(src).exists():
                shutil.move(dst, src)
                moved += 1
        except Exception:
            pass
    logs[-1].rename(logs[-1].with_suffix(".undone"))
    return moved


# ---------------- your own scripts (pen drive \\scripts folder) ----------------
def list_scripts():
    return sorted(p.name for p in SCRIPTS.iterdir() if p.suffix.lower() in (".py", ".bat", ".cmd", ".ps1", ".sh"))


def find_script(name):
    names = list_scripts()
    want = str(name or "").lower().strip()
    exact = [n for n in names if Path(n).stem.lower() == want or n.lower() == want]
    if exact:
        return SCRIPTS / exact[0]
    close = difflib.get_close_matches(want, [Path(n).stem.lower() for n in names], n=1, cutoff=0.5)
    if close:
        return SCRIPTS / next(n for n in names if Path(n).stem.lower() == close[0])
    part = [n for n in names if want and want in n.lower()]
    return SCRIPTS / part[0] if part else None


def run_file(path, timeout=120):
    s = path.suffix.lower()
    if s == ".py":
        cmd = [str(PYTHON), str(path)]
    elif s in (".bat", ".cmd"):
        cmd = ["cmd", "/c", str(path)]
    elif s == ".ps1":
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)]
    elif s == ".sh":
        bash = shutil.which("bash") or r"C:\Program Files\Git\bin\bash.exe"
        if not Path(bash).exists():
            return 1, "Bash is not installed on this computer."
        cmd = [bash, str(path)]
    else:
        return 1, "Unknown script type."
    env = dict(os.environ, PYTHONUTF8="1")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=str(path.parent),
                           creationflags=NO_WINDOW, env=env, encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (("\n" + r.stderr) if r.returncode and r.stderr else "")
        (LOGS / f"run_{time.strftime('%Y%m%d_%H%M%S')}_{path.stem}.txt").write_text(out, encoding="utf-8")
        return r.returncode, out.strip()
    except subprocess.TimeoutExpired:
        return 1, f"The script took longer than {timeout} seconds, so I stopped it."


# ---------------- Windows settings ----------------
SETTINGS_PAGES = {
    "wifi": "ms-settings:network-wifi", "network": "ms-settings:network", "bluetooth": "ms-settings:bluetooth",
    "display": "ms-settings:display", "sound": "ms-settings:sound", "battery": "ms-settings:batterysaver",
    "battery_saver": "ms-settings:batterysaver", "notifications": "ms-settings:notifications",
    "update": "ms-settings:windowsupdate", "apps": "ms-settings:appsfeatures", "privacy": "ms-settings:privacy",
    "wallpaper": "ms-settings:personalization-background", "personalization": "ms-settings:personalization",
    "storage": "ms-settings:storagesense", "mouse": "ms-settings:mousetouchpad", "keyboard": "ms-settings:typing",
    "night_light": "ms-settings:nightlight", "focus": "ms-settings:quiethours", "time": "ms-settings:dateandtime",
    "about": "ms-settings:about", "camera": "ms-settings:privacy-webcam", "microphone": "ms-settings:privacy-microphone",
}


def open_settings(page):
    key = re.sub(r"[\s-]+", "_", str(page or "").lower()).strip("_")
    uri = SETTINGS_PAGES.get(key) or ("ms-settings:" if key in ("", "settings") else None)
    if not uri:
        close = difflib.get_close_matches(key, SETTINGS_PAGES, n=1, cutoff=0.6)
        uri = SETTINGS_PAGES[close[0]] if close else None
    if uri:
        os.startfile(uri)
    return bool(uri)


def set_dark_mode(dark):
    import winreg
    k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                       0, winreg.KEY_SET_VALUE)
    for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
        winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, 0 if dark else 1)
    winreg.CloseKey(k)
    # tell open windows the theme changed
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "ImmersiveColorSet", 2, 2000, None)


# ---------------- media ----------------
MEDIA_KEYS = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2, "mute": 0xAD,
              "volume_up": 0xAF, "volume_down": 0xAE}


def press_key(vk, times=1):
    k = ctypes.windll.user32.keybd_event
    for _ in range(times):
        k(vk, 0, 0, 0)
        k(vk, 0, 2, 0)
        time.sleep(0.01)


def set_volume(pct):
    pct = max(0, min(100, int(pct)))
    press_key(0xAE, 50)               # down to 0 (each step is 2 %)
    press_key(0xAF, round(pct / 2))
    return pct


# ---------------- workflows (a list of normal JARVIS commands) ----------------
def workflows():
    return _load(WORKFLOWS, {})


def save_workflow(name, steps):
    wf = workflows()
    wf[str(name).strip().lower()] = [str(s).strip() for s in steps if str(s).strip()]
    _save(WORKFLOWS, wf)


def delete_workflow(name):
    wf = workflows()
    key = find_workflow(name)
    if key:
        wf.pop(key)
        _save(WORKFLOWS, wf)
    return key


def find_workflow(name):
    wf = workflows()
    want = str(name or "").strip().lower()
    if want in wf:
        return want
    close = difflib.get_close_matches(want, list(wf), n=1, cutoff=0.5)
    return close[0] if close else None


# ---------------- Gemini-written helper scripts ----------------
SCRIPT_PROMPT = """You write ONE small, safe Python 3 script for Windows that does the user's computer task.
Rules:
- Use only the Python standard library. Use pathlib. The user's home folder is Path.home()
  (Desktop/Documents/Downloads may also be under Path.home()/'OneDrive').
- NEVER delete anything. Instead of deleting, move files into Path.home()/'Desktop'/'JARVIS_Trash'.
- Never touch C:\\Windows, Program Files, system files, the registry, or any file named key.txt.
- No network access, no installing packages, no shutdown.
- Print a short, friendly summary of what you did at the end (one or two lines), e.g. "Renamed 12 photos."
Reply with ONLY the Python code, no explanations, no markdown fences."""

DANGER = re.compile(r"rmtree|os\.remove|os\.unlink|\.unlink\(|\.rmdir\(|os\.rmdir|remove-item|\bdel\s+/|\brd\s+/|"
                    r"format\s+[a-z]:|reg\s+delete|winreg|shutdown|key\.txt|\\\\windows|system32|program files|"
                    r"urllib|requests|socket|pip\s+install|os\.system\(|subprocess|"
                    # AGENT_PATCH: other ways to reach the same things
                    r"os\.popen|os\.exec|os\.spawn|os\.startfile|os\.kill|os\.truncate|\.truncate\(|__import__|importlib|"
                    r"\beval\(|\bexec\(|getattr\(|ctypes|http\.client|ftplib|smtplib|webbrowser|from os import|owner_voice|"
                    r"import os as|import shutil as|from shutil import", re.I)


def write_script(client, task, models=("gemini-3.5-flash-lite", "gemini-3.6-flash")):
    from google.genai import types
    last = None
    for m in models:
        try:
            r = client.models.generate_content(model=m, contents=[f"Task: {task}"],
                config=types.GenerateContentConfig(system_instruction=SCRIPT_PROMPT, temperature=0.2))
            code = re.sub(r"^```(?:python)?\s*|\s*```$", "", (r.text or "").strip())
            return code
        except Exception as error:
            last = error
    raise last


def check_script(code):
    m = DANGER.search(code)
    return (False, m.group(0)) if m else (True, "")


def run_code(code, timeout=90):
    path = LOGS / f"auto_{time.strftime('%Y%m%d_%H%M%S')}.py"
    path.write_text(code, encoding="utf-8")
    env = dict(os.environ, PYTHONUTF8="1")
    try:
        r = subprocess.run([str(PYTHON), "-I", str(path)], capture_output=True, text=True, timeout=timeout,
                           cwd=str(Path.home()), creationflags=NO_WINDOW, env=env, encoding="utf-8", errors="replace")
        out = (r.stdout or "").strip() or (r.stderr or "").strip()[-400:]
        path.with_suffix(".log").write_text((r.stdout or "") + "\n" + (r.stderr or ""), encoding="utf-8")
        return r.returncode, out
    except subprocess.TimeoutExpired:
        return 1, "The task took too long, so I stopped it."
