"""The START JARVIS button: starts JARVIS and the pet together, whatever is already running."""
import ctypes, json, os, subprocess, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
PY = BASE / "python" / "python.exe"
PYW = BASE / "python" / "pythonw.exe"
k32 = ctypes.windll.kernel32
NO_WINDOW = 0x08000000


def running(name):
    h = k32.OpenMutexW(0x00100000, False, name)
    if h:
        k32.CloseHandle(h)
    return bool(h)


pet, jarvis = running("JarvisPetRunning"), running("JarvisAssistantRunning")

if not jarvis:
    # Start JARVIS straight away (same way the pet does).
    out = open(BASE / "jarvis_output.log", "a", encoding="utf-8")
    subprocess.Popen([str(PY), "-u", str(BASE / "jarvis_desktop_test.py")], cwd=str(BASE),
                     env=dict(os.environ, PYTHONUTF8="1"), stdin=subprocess.DEVNULL,
                     stdout=out, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
if not pet:
    # JARVIS is already being started here, so the pet must not start a second one.
    subprocess.Popen([str(PYW), str(BASE / "jarvis_pet.py"), "--no-autostart"], cwd=str(BASE))
if pet and jarvis:
    # Both already running: just open the dashboard.
    (BASE / "pet_command.json").write_text(json.dumps({"action": "show", "time": time.time()}))
