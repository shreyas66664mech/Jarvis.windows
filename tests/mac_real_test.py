"""Runs the helper's harmless actions on a real Mac (made for GitHub's test Mac: it opens and closes apps).
It sends no message, and never sleeps, locks, restarts or shuts down."""
import base64, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mac"))
import jarvis_mac as M
bad = 0
def show(name, r, must=True):
    global bad
    ok = bool(r[0]); bad += (not ok and must)
    print("ok  " if ok else "BAD " if must else "note", name, "->", r[1][:150], flush=True)
print("known apps:", len(M.apps()))
for n in ("Notes", "the app store", "calculator", "settings", "safari", "terminal", "gallery"): show("find " + n, (M.find_app(n), str(M.find_app(n))))
# every script must be understood by this macOS (compiled, not run)
import re
src = Path(M.__file__).read_text(encoding="utf-8")
scripts = {"imessage": M.SEND["imessage"], "mail": M.SEND["mail"], "front": M.FRONT, "return": M.RETURN, "reminder": M.REMIND, "note": M.NOTE,
           "shut down": 'tell application "System Events" to shut down', "restart": 'tell application "System Events" to restart', "sleep": 'tell application "System Events" to sleep',
           "lock": 'tell application "System Events" to keystroke "q" using {control down, command down}'}
for k, s in scripts.items():
    show("script " + k, M.run("osacompile", "-o", tempfile.mktemp(suffix=".scpt"), "-e", "on run argv\n" + s + "\nend run"))
calls = []; real = M.run
def spy(*a, timeout=30):
    r = real(*a, timeout=timeout); calls.append((a, r)); return r
M.run = spy
def go(name, a, t, must=True):
    calls.clear(); r = M.do(a, t); show(name, r, must)
    if not r[0]:
        for c, x in calls[-2:]: print("       ", " ".join(c)[-110:].replace("\n", " / "), "=>", x[1][:200])
    return r
go("open Calculator", "app", "calculator"); time.sleep(3)
print("     running:", bool(subprocess.run(["pgrep", "-x", "Calculator"], capture_output=True).stdout))
go("close Calculator", "quit", "calculator"); time.sleep(2)
print("     still running:", bool(subprocess.run(["pgrep", "-x", "Calculator"], capture_output=True).stdout))
go("dark mode", "settings", "dark_mode", False); print("     look now:", real("defaults", "read", "-g", "AppleInterfaceStyle")[1][:20]); go("light mode", "settings", "light_mode", False)
for p in M.PANES: go("settings " + p, "settings", p)
go("volume 30", "media", "volume:30", False); print("     volume now:", M.volume()); go("mute", "media", "mute", False)
go("battery", "system", "battery"); go("health", "system", "health"); go("screenshot", "system", "screenshot", False)
r = go("look at the screen", "screen", "", False); print("     picture bytes:", len(base64.b64decode(r[2])) if len(r) > 2 else 0)
go("clipboard", "clipboard", ""); go("shortcuts", "shortcut", "list"); go("web page", "url", "https://example.com")
(M.HOME / "Documents").mkdir(exist_ok=True); f = M.HOME / "Documents" / "jarvis physics test.txt"; f.write_text("x"); go("open a file", "file", "physics test")
go("note", "note", "JARVIS test note", False); go("reminder", "reminder", {"text": "JARVIS test", "when": "2030-02-28T18:05:00"}, False)
s, x = M.script(M.REMIND.rsplit("\n", 1)[0] + "\nreturn (d as «class isot» as string)", "x", "2030", "2", "28", "65100"); show("reminder time is right", (x == "2030-02-28T18:05:00", x))
# the see-through window with the bar: is it really on the screen, and does it go away?
import ctypes, os
OUT = Path(os.environ.get("BAR_PICTURES", tempfile.mkdtemp())); OUT.mkdir(parents=True, exist_ok=True)
def picture(name):
    real("screencapture", "-x", "-m", "-t", "png", str(OUT / (name + ".png")))
    real("sips", "-s", "format", "bmp", str(OUT / (name + ".png")), "--out", str(OUT / "p.bmp")); b = (OUT / "p.bmp").read_bytes() if (OUT / "p.bmp").exists() else b""
    if not b: return 0, 0
    at, w, h, bits = int.from_bytes(b[10:14], "little"), int.from_bytes(b[18:22], "little", signed=True), int.from_bytes(b[22:26], "little", signed=True), int.from_bytes(b[28:30], "little") // 8
    row = (w * bits + 3) // 4 * 4; dark = cyan = 0
    for y in range(0, abs(h) // 2, 3):                          # the upper half, around the middle
        r = at + (y if h < 0 else abs(h) - 1 - y) * row
        for x in range(w * 3 // 10, w * 7 // 10, 3):
            B, G, R = b[r + x * bits], b[r + x * bits + 1], b[r + x * bits + 2]
            dark += R < 16 and G < 16 and B < 20; cyan += B > 200 and G > 180 and R < 140
    return dark, cyan
run_off = picture("0_before"); M.do("bar", {"open": True, "mode": 1}); time.sleep(.2); alive = M.BAR.proc.poll() is None
for i in range(6): time.sleep(.35); picture(f"1_open_{i}")
time.sleep(2.5); run_bar = picture("2_bar")
M.do("bar", {"mode": 3, "say": True, "secs": 8, "line": "A neural network learns from examples."}); M.do("bar", {"card": {"kind": "Concept explanation", "title": "Neural networks", "steps": [["Input layer", "Receives the data."], ["Hidden layers", "Find patterns."], ["Output layer", "Gives the answer."]]}})
time.sleep(3); run_card = picture("3_card"); M.do("bar", {"open": False, "mode": 0}); time.sleep(5); run_end = picture("4_closed")
print("     dark and cyan points: before", run_off, "bar", run_bar, "card", run_card, "closed", run_end)
show("the window runs", (alive and M.BAR.proc.poll() is None, "osascript"))
show("the bar is on the screen", (run_bar[0] > run_off[0] + 300 and run_bar[1] > run_off[1], str(run_bar)))
show("the card is on the screen", (run_card[0] > run_bar[0] + 1500 and run_card[1] > run_bar[1] + 100, str(run_card)))
show("it goes away", (abs(run_end[0] - run_off[0]) < 300, str(run_end)))
print("     its processor time:", real("ps", "-o", "time=,rss=", "-p", str(M.BAR.proc.pid))[1])
M.BAR.proc.kill(); print("PROBLEMS:", bad); sys.exit(1 if bad else 0)
