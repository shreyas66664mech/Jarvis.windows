"""
JARVIS desktop pet - a real see-through 3D dragon on the Windows desktop.

- Starts JARVIS automatically (unless --no-autostart is given).
- JARVIS off       -> sleeps right where it is. Click it to start JARVIS.
- After "Go"       -> flies to the Wi-Fi icon and waits there until "Hey JARVIS".
- After "Stop"     -> falls asleep right where it is.
- JARVIS ready     -> plays around the screen (until the first "Go").
- Dashboard open   -> flies home and watches, flapping its wings.
- Click            -> start JARVIS (if off) or open the dashboard.
- Drag             -> move it. Where you drop it becomes its home.
- Right-click      -> Open JARVIS / Stop JARVIS / Close pet.

The 3D drawing is done in pet_render.py (Python + numpy, no browser),
so only the dragon itself is visible: no box, no background.
"""

import base64
import ctypes
import ctypes.wintypes as wt
import json
import math
import os
import random
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

# Sharp pixels on scaled screens (must happen before the window exists).
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import tkinter as tk  # noqa: E402

from pet_render import KEY_RGB, PetRenderer  # noqa: E402
import robot_sprite  # noqa: E402  ROBOT_PETS_PATCH
import numpy as np  # noqa: E402
import jarvis_bar_link as BARL  # noqa: E402  BAR_V112

# ------------------------------------------------------------ settings
PET_WIDTH = 80           # pet size (at 100% Windows scaling)
PET_HEIGHT = 100
ROBOT_SIZE = 120         # boy / girl robot height (at 100% scaling)
SIT_AFTER_GO = 60        # seconds it sits and waits after "Go" or a drag
FLY_SPEED = 170          # pixels per second while roaming (at 100% scaling)
FPS_DRAW = 15            # 3D frames per second
FPS_REST = 5             # SPEED_UP_PATCH: frames per second while the pet is just resting
FPS_MOVE = 60            # window movement updates per second

JARVIS_SCRIPT = BASE / "jarvis_desktop_test.py"
PYTHON_EXE = BASE / "python" / "python.exe"
STATE_FILE = BASE / "pet_state.json"
COMMAND_FILE = BASE / "pet_command.json"
HOME_FILE = BASE / "pet_home.json"
LOG_FILE = BASE / "error.log"

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
KEY_HEX = "#%02x%02x%02x" % KEY_RGB


def log(message):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} PET: {message}\n")
    except Exception:
        pass


def jarvis_running():
    handle = kernel32.OpenMutexW(0x00100000, False, "JarvisAssistantRunning")
    if handle:
        kernel32.CloseHandle(handle)
        return True
    return False


def write_json_atomic(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def work_area():
    rect = wt.RECT()
    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
    return rect.left, rect.top, rect.right, rect.bottom


WIFI_PS = (
    "Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes;"
    "$A=[System.Windows.Automation.AutomationElement];"
    "$tb=$A::RootElement.FindFirst('Children',(New-Object System.Windows.Automation.PropertyCondition($A::ClassNameProperty,'Shell_TrayWnd')));"
    "foreach($e in $tb.FindAll('Descendants',[System.Windows.Automation.Condition]::TrueCondition)){"
    "if($e.Current.Name -match 'Wi-?Fi|Network|Internet'){$r=$e.Current.BoundingRectangle;"
    "if($r.Width -gt 0){'{0} {1} {2} {3}' -f [int]$r.X,[int]$r.Y,[int]$r.Width,[int]$r.Height;break}}}"
)


def find_wifi_icon():
    """Screen rectangle (x, y, w, h) of the Wi-Fi/network icon, or None."""
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", WIFI_PS],
                             capture_output=True, text=True, timeout=20,
                             creationflags=0x08000000).stdout.split()
        if len(out) >= 4:
            return tuple(int(v) for v in out[:4])
    except Exception:
        log(traceback.format_exc())
    return None


def screen_scale():
    try:
        return user32.GetDpiForSystem() / 96.0
    except Exception:
        return 1.0


class Pet:

    def __init__(self, autostart=True):
        self.scale = screen_scale()
        self.w = int(round(PET_WIDTH * self.scale))
        self.h = int(round(PET_HEIGHT * self.scale))
        self.choice = robot_sprite.get_choice() or "dragon"      # ROBOT_PETS_PATCH
        self.make_renderer()

        self.root = tk.Tk()
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=KEY_HEX)
        self.root.attributes("-transparentcolor", KEY_HEX)
        self.label = tk.Label(self.root, bg=KEY_HEX, bd=0, highlightthickness=0, cursor="hand2")
        self.label.pack()
        self.photo = None
        self.bar, self.bar_spot = BARL.state(), BARL.pet()          # BAR_V112: the bar at the top of the screen
        self.size_k, self.bar_was, self.img = 1.0, False, None

        # state
        self.launch_until = 0.0
        self.home = self.load_home()
        self.pos = list(map(float, self.home))
        self.target = None
        self.arrived = False
        self.pause_until = 0.0
        self.sit_until = time.time() + 20
        self.was_dashboard = False
        self.was_running = False
        self.wait_spot = False                # True after "Go": sit on the Wi-Fi icon
        self.wifi_rect = None
        threading.Thread(target=self.watch_wifi, daemon=True).start()
        threading.Thread(target=self.watch_phone, daemon=True).start()      # WAKE_PATCH
        self.jstate = {"running": False, "launching": False, "dashboard": False, "status": ""}
        self.next_state = 0.0
        self.moving = False
        self.vx = 1.0
        self.drag = None
        self.last_draw = time.time()
        self.last_move = time.time()

        self.menu = tk.Menu(self.root, tearoff=0, postcommand=self.menu_names)      # NAMES_PATCH
        self.menu.add_command(label="Open JARVIS", command=self.clicked)
        self.menu.add_command(label="Stop JARVIS", command=self.stop_jarvis)
        self.menu.add_command(label="Change pet...", command=self.change_pet)
        self.menu.add_separator()
        self.menu.add_command(label="Close pet", command=self.quit)

        self.label.bind("<ButtonPress-1>", self.on_press)
        self.label.bind("<B1-Motion>", self.on_motion)
        self.label.bind("<ButtonRelease-1>", self.on_release)
        self.label.bind("<Button-3>", self.on_menu)

        self.place(*self.home)
        self.draw()
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        if autostart:
            self.root.after(500, self.launch_jarvis)
        self.root.after(int(1000 / FPS_MOVE), self.move_tick)
        self.root.after(int(1000 / FPS_DRAW), self.draw_tick)
        self.root.after(200, self.bar_tick)

    # ------------------------------------------------------------ BAR_V112: "Hey Jarvis": the pet jumps into its circle of light
    def bar_tick(self):
        wait = 50
        try:
            now = time.time()
            s = self.bar.get()
            self.bar_spot.put({"x": self.pos[0], "y": self.pos[1], "w": self.w, "h": self.h, "t": now, "hwnd": user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()})
            k = BARL.pet_scale(s, now)
            is_open = BARL.fresh(s) and bool(s.get("open")) and not s.get("dash")
            if self.bar_was and not is_open and not s.get("dash"):
                self.sit(SIT_AFTER_GO)                              # "Go": it comes out here, then waits on the Wi-Fi icon
                self.wait_spot = True
            self.bar_was = is_open
            if k != self.size_k:
                if k <= 0.02:
                    self.root.withdraw()
                elif self.size_k <= 0.02:
                    self.root.deiconify(); self.root.attributes("-topmost", True)
                self.size_k = k
                if k > 0.02 and self.img is not None:
                    self.show_img()
                wait = 16
            elif is_open and k > 0.02 or (BARL.fresh(s) and now - s.get("shut_t", 0) < 2):
                wait = 16
        except Exception:
            log(traceback.format_exc())
        self.root.after(wait, self.bar_tick)

    def show_img(self):
        img, k = self.img, self.size_k
        if k < 0.995:                                               # smaller around its middle; only its own colours, so no box appears
            h, w = img.shape[:2]
            y, x = np.arange(h), np.arange(w)
            sy, sx = np.round((y - h / 2) / k + h / 2).astype(int), np.round((x - w / 2) / k + w / 2).astype(int)
            ok = ((sy >= 0) & (sy < h))[:, None] & ((sx >= 0) & (sx < w))[None, :]
            small = img[np.clip(sy, 0, h - 1)][:, np.clip(sx, 0, w - 1)]
            img = np.where(ok[:, :, None], small, np.array(KEY_RGB, np.uint8))
        ppm = b"P6 %d %d 255\n" % (self.w, self.h) + img.astype(np.uint8).tobytes()
        if self.photo is None:
            self.photo = tk.PhotoImage(data=ppm, format="PPM")
            self.label.configure(image=self.photo)
        else:
            self.photo.configure(data=ppm, format="PPM")

    # ------------------------------------------------------------ robot pets (ROBOT_PETS_PATCH)
    def make_renderer(self):
        if self.choice in ("boy", "girl"):
            self.w, self.h = robot_sprite.window_size(self.scale, self.choice, ROBOT_SIZE)   # CUTOUT_PATCH
            self.renderer = robot_sprite.RobotRenderer(self.w, self.h, self.choice)   # BACK_2D: the robot pictures the owner liked
        else:
            self.w = int(round(PET_WIDTH * self.scale))
            self.h = int(round(PET_HEIGHT * self.scale))
            self.renderer = PetRenderer(self.w, self.h, supersample=2)

    def switch_pet(self, choice):
        if choice == self.choice or choice not in ("boy", "girl", "dragon"):
            return
        self.choice = choice
        self.make_renderer()
        self.photo = None                 # new size -> new picture
        self.pos = list(self.clamp(*self.pos))
        self.place(*self.pos)
        log("DIAG: pet switched to " + choice)

    def change_pet(self):
        self.switch_pet(robot_sprite.ask_choice(self.root))

    # ------------------------------------------------------------ position
    def place(self, x, y):
        self.root.geometry(f"{self.w}x{self.h}+{int(round(x))}+{int(round(y))}")

    def default_home(self):
        left, top, right, bottom = work_area()
        return right - self.w - int(12 * self.scale), bottom - self.h + int(4 * self.scale)

    def clamp(self, x, y):
        left, top, right, bottom = work_area()
        return (max(left, min(int(x), right - self.w)),
                max(top, min(int(y), bottom - self.h + int(4 * self.scale))))

    def load_home(self):
        try:
            d = json.loads(HOME_FILE.read_text(encoding="utf-8"))
            return self.clamp(d["x"], d["y"])
        except Exception:
            return self.clamp(*self.default_home())

    # ------------------------------------------------------------ JARVIS
    def read_state(self):
        running = jarvis_running()
        st = {"running": running, "launching": (not running) and time.time() < self.launch_until,
              "dashboard": False, "status": ""}
        if running:
            self.launch_until = 0.0
            try:
                data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
                st["dashboard"] = bool(data.get("dashboard"))
                st["status"] = str(data.get("status") or "")
            except Exception:
                pass
        return st

    def send_jarvis(self, action):
        try:
            write_json_atomic(COMMAND_FILE, {"action": action, "time": time.time()})
        except Exception:
            log(traceback.format_exc())

    def launch_jarvis(self):
        if jarvis_running() or time.time() < self.launch_until:
            return
        self.launch_until = time.time() + 40
        log("starting JARVIS")
        try:
            COMMAND_FILE.unlink(missing_ok=True)
            out = open(BASE / "jarvis_output.log", "a", encoding="utf-8")
            subprocess.Popen(
                [str(PYTHON_EXE), "-u", str(JARVIS_SCRIPT)],
                cwd=str(BASE), env=dict(os.environ, PYTHONUTF8="1"),
                stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                creationflags=0x08000000,  # no console window
            )
        except Exception:
            self.launch_until = 0.0
            log(traceback.format_exc())

    def clicked(self):
        if hasattr(self.renderer, "clicked"):
            self.renderer.clicked()            # ROBOT_PETS_PATCH: it reacts to a click
        if jarvis_running():
            self.send_jarvis("show")
        else:
            self.launch_until = 0.0
            self.launch_jarvis()

    def stop_jarvis(self):
        if jarvis_running():
            self.send_jarvis("stop")

    def quit(self):
        self.root.destroy()

    # ------------------------------------------------------------ mouse
    def on_press(self, e):
        self.drag = {"x": e.x_root, "y": e.y_root, "ox": self.pos[0], "oy": self.pos[1], "moved": False}

    def on_motion(self, e):
        if not self.drag:
            return
        dx, dy = e.x_root - self.drag["x"], e.y_root - self.drag["y"]
        if not self.drag["moved"] and math.hypot(dx, dy) < 4:
            return
        self.drag["moved"] = True
        self.moving = False
        self.pos = [self.drag["ox"] + dx, self.drag["oy"] + dy]
        self.place(*self.pos)

    def on_release(self, e):
        d, self.drag = self.drag, None
        if not d:
            return
        if d["moved"]:
            self.home = self.clamp(*self.pos)
            self.pos = list(map(float, self.home))
            self.place(*self.pos)
            try:
                write_json_atomic(HOME_FILE, {"x": self.home[0], "y": self.home[1]})
            except Exception:
                log(traceback.format_exc())
            self.wait_spot = False
            self.sit(SIT_AFTER_GO)
        else:
            self.clicked()

    def on_menu(self, e):
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    # ------------------------------------------------------------ behaviour
    def sit(self, seconds):
        self.sit_until = time.time() + seconds
        self.target = None

    def pick_target(self):
        left, top, right, bottom = work_area()
        return (random.randint(left + 10, max(left + 11, right - self.w - 10)),
                random.randint(top + 40, max(top + 41, bottom - self.h)))

    def watch_wifi(self):
        while True:
            rect = find_wifi_icon()
            if rect:
                self.wifi_rect = rect
            time.sleep(60)

    # ------------------------------------------------------------ WAKE_PATCH: the owner's phone calls while JARVIS is closed
    def menu_names(self):
        """NAMES_PATCH: the menu shows the name the owner gave"""
        try:
            import jarvis_names
            jarvis_names._load()
            self.menu.entryconfig(0, label="Open " + jarvis_names.bot())
            self.menu.entryconfig(1, label="Stop " + jarvis_names.bot())
        except Exception:
            log(traceback.format_exc())

    def watch_phone(self):
        try:
            import jarvis_call
            jarvis_call._log = lambda m: log("phone: " + str(m)[:150])
            line = jarvis_call.line()
            while True:                                  # OWNERLINK_V1: when another phone becomes the owner, listen to that one
                while line is None:                      # NAMES_PATCH: a phone can be connected later
                    time.sleep(10)
                    line = jarvis_call.line()
                def new(at=[0.0, False]):
                    if time.time() - at[0] > 5:
                        at[0] = time.time()
                        try:
                            at[1] = base64.b64decode(json.loads(jarvis_call.LINK.read_text(encoding="utf-8"))["key"]) != line.key
                        except FileNotFoundError:
                            at[1] = True                 # the owner said "forget my phone"
                        except (OSError, ValueError, KeyError):
                            pass
                    return at[1]
                line.listen("ph", lambda m: self.phone_knock(line, m), new, cap=8)
                jarvis_call._LINE[0] = None
                line = jarvis_call.line()
        except Exception:
            log(traceback.format_exc())

    def phone_knock(self, line, m):
        """Only messages locked with the owner's secret key come here. A running JARVIS answers by itself."""
        if m.get("k") != "dial" or abs(time.time() * 1000 - m["t"]) > 60000:
            return
        door = str(m.get("d"))[:64]
        if jarvis_running():                             # FAST_V1: it may still be starting and not hear the phone yet
            def later():
                time.sleep(3)                            # a running JARVIS has answered by now, and the phone ignores this
                line.send("pc", {"k": "wake", "d": door})
            if not m.get("q"):
                threading.Thread(target=later, daemon=True).start()
            return
        if m.get("q"):                                   # "is my laptop on?" only asks, it starts nothing
            line.send("pc", {"k": "shut", "d": door})
            return
        log("the phone calls, so JARVIS is started")
        self.launch_jarvis()
        line.send("pc", {"k": "wake", "d": door})

    def wifi_spot(self):
        """Window position so the pet sits on top of the Wi-Fi icon."""
        r = self.wifi_rect
        if not r:
            return None
        x, y, w, h = r
        return (x + w / 2 - self.w / 2, y - self.h + int(14 * self.scale))

    def move_tick(self):
        try:
            now = time.time()
            dt = min(0.05, now - self.last_move)
            self.last_move = now
            if now >= self.next_state:
                self.next_state = now + 0.25
                self.jstate = self.read_state()
                _c = robot_sprite.get_choice()          # ROBOT_PETS_PATCH: changed by voice
                if _c and _c != self.choice:
                    self.switch_pet(_c)
                if self.was_dashboard and not self.jstate["dashboard"]:
                    self.sit(SIT_AFTER_GO)          # "Go" was said
                    self.wait_spot = True
                self.was_dashboard = self.jstate["dashboard"]
                if self.jstate["running"] and not self.was_running:
                    self.wait_spot = False          # JARVIS just started: free to play
                self.was_running = self.jstate["running"]

            if self.size_k < 1:                          # BAR_V112: inside the circle: it stays where it jumped in
                self.moving, self.target = False, None
            elif not self.drag or not self.drag["moved"]:
                st = self.jstate
                if (not st["running"]) or st["dashboard"] or self.wait_spot or now < self.sit_until:
                    if not st["running"]:
                        goal = tuple(self.pos)              # stopped: sleeps right where it is
                    elif st["dashboard"]:
                        goal = self.home                    # dashboard open: comes home and watches
                    elif self.wait_spot:
                        goal = self.wifi_spot() or self.home   # after "Go": waits on the Wi-Fi icon
                    else:
                        goal = self.home
                    self.target = None
                else:
                    if self.target is None:
                        self.target, self.arrived = self.pick_target(), False
                    elif self.close_to(self.target):
                        if not self.arrived:
                            self.arrived = True        # hover and look around
                            self.pause_until = now + random.uniform(2.5, 6.0)
                        elif now > self.pause_until:
                            self.target, self.arrived = self.pick_target(), False
                    goal = self.target
                dx, dy = goal[0] - self.pos[0], goal[1] - self.pos[1]
                dist = math.hypot(dx, dy)
                speed = FLY_SPEED * self.scale
                if dist > 1.5:
                    step = min(dist, max(30.0, min(speed, dist * 2.5)) * dt)
                    self.pos[0] += dx / dist * step
                    self.pos[1] += dy / dist * step
                    self.moving = dist > 6
                    if abs(dx) > 2:
                        self.vx = 1.0 if dx > 0 else -1.0
                    self.place(*self.pos)
                else:
                    self.moving = False
        except Exception:
            log(traceback.format_exc())
        self.root.after(int(1000 / (FPS_MOVE if self.moving or self.target is not None else 20)), self.move_tick)  # SPEED_UP_PATCH

    def close_to(self, p):
        return abs(p[0] - self.pos[0]) < 2 and abs(p[1] - self.pos[1]) < 2

    def mood(self):
        st = self.jstate
        if not st["running"]:
            return "launching" if (st["launching"] or time.time() < self.launch_until) else "sleep"
        if any(w in st["status"].upper() for w in ("PROCESSING", "THINKING", "WORKING")):
            return "working"
        if self.moving:
            return "flying"
        if st["dashboard"]:
            return "awake"
        return "idle"

    def draw_tick(self):
        try:
            self.draw()
        except Exception:
            log(traceback.format_exc())
        busy = self.moving or self.mood() in ("working", "launching", "flying")   # SPEED_UP_PATCH
        self.root.after(int(1000 / (FPS_DRAW if busy else FPS_REST)), self.draw_tick)

    def draw(self):
        now = time.time()
        dt = min(0.2, now - self.last_draw)
        self.last_draw = now
        px, py = self.root.winfo_pointerxy()
        cx, cy = self.pos[0] + self.w / 2, self.pos[1] + self.h / 2
        lim = 400 * self.scale
        move = {"vx": self.vx,
                "lx": max(-1.0, min(1.0, (px - cx) / lim)),
                "ly": max(-1.0, min(1.0, (py - cy) / lim))}
        self.renderer.update(dt, self.mood(), move)
        if self.size_k <= 0.02 and self.img is not None:
            return                                                  # BAR_V112: nobody sees it now
        self.img = np.asarray(self.renderer.render())
        self.show_img()

    def run(self):
        self.root.mainloop()


def main():
    testing = "--test" in sys.argv          # for checks: no JARVIS start, no single-pet lock
    mutex = None if testing else kernel32.CreateMutexW(None, False, "JarvisPetRunning")
    if not testing and kernel32.GetLastError() == 183:
        return  # The pet is already on the desktop.
    if not robot_sprite.get_choice():          # ROBOT_PETS_PATCH: ask once, before JARVIS starts
        robot_sprite.ask_choice()
    Pet(autostart=not testing and "--no-autostart" not in sys.argv).run()
    if not mutex:
        return
    kernel32.CloseHandle(mutex)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log(traceback.format_exc())
        raise
