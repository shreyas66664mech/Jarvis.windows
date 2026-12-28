"""Boy / girl robot pet for the Windows desktop pet (jarvis_pet.py).
Same job as pet_render.PetRenderer: update(dt, mood, move) then render() -> HxWx3 uint8 picture,
where KEY_RGB pixels become see-through. 8 expressions (pets/<who>_<expr>.png, round hologram discs)
and a motion for each: float, talk, sleep, sit, bounce, shake, pop, sway, tilt, proud, hop."""
import json
import math
import random
import time
from pathlib import Path

import numpy as np
from PIL import Image

from pet_render import KEY_RGB

BASE = Path(__file__).resolve().parent
PETS = BASE / "pets"
CHOICE_FILE = BASE / "pet_choice.json"
STATE_FILE = BASE / "pet_state.json"
EXPR = ["happy", "curious", "sleepy", "excited", "angry", "surprised", "thinking", "confident"]
MOTION = {"happy": "float", "curious": "tilt", "sleepy": "sleep", "excited": "bounce", "angry": "shake",
          "surprised": "pop", "thinking": "sway", "confident": "proud"}
ANGRY = ("recognise your voice", "recognize your voice", "not recognised", "not recognized", "not recognise", "not recognize", "only my owner", "only take commands", "couldn't", "could not",
         "error", "failed", "not allowed", "blocked")
DONE = ("done", "opening", "opened", "sent", "saved", "playing", "reminder set", "alarm set", "i've ",
        "added", "turned on", "turned off", "all set", "great")


def get_choice():
    try:
        p = json.loads(CHOICE_FILE.read_text(encoding="utf-8")).get("pet")
        return p if p in ("boy", "girl", "dragon") else ""
    except Exception:
        return ""


def set_choice(p):
    CHOICE_FILE.write_text(json.dumps({"pet": p, "time": time.time()}), encoding="utf-8")


class RobotRenderer:
    def __init__(self, w, h, who="boy"):
        self.w, self.h, self.who = w, h, who
        # cut-out frames (transparent, all on one shared canvas). S = frame height on screen;
        # the window has room above (hop/bounce/pop) and below (sit/sleep) so nothing is clipped.
        first = Image.open(PETS / f"{who}_{EXPR[0]}.png")
        self.aspect = first.width / first.height
        self.size = S = max(16, int(min(h / HEAD_H, w / (self.aspect * HEAD_W))))
        self.fw = max(8, int(round(S * self.aspect)))
        self.frames = {}
        for e in EXPR:
            im = Image.open(PETS / f"{who}_{e}.png").convert("RGBA").resize((self.fw, S), Image.LANCZOS)
            self.frames[e] = im                            # soft alpha; made hard + outlined per frame
        self.cache = {}
        self.t = 0.0
        self.expr, self.motion = "happy", "float"
        self.idle_since = time.time()
        self.poke_until, self.poke = 0.0, ("excited", "bounce")
        self.msg, self.msg_at, self.status, self.was_status = "", 0.0, "", ""
        self.woke_at = 0.0
        self.extra_t = 0.0
        self.extra = ""

    def clicked(self):
        self.poke = random.choice([("excited", "bounce"), ("happy", "hop"), ("surprised", "pop")])
        self.poke_until = time.time() + 1.8
        self.idle_since = time.time()

    def _read_extra(self):
        """pet_state.json also carries JARVIS's last message (written by the bridge)."""
        try:
            d = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return
        m = str(d.get("message") or "")
        if m and m != self.msg:
            self.msg, self.msg_at = m, time.time()
        self.status = str(d.get("status") or "")
        self.study = bool(d.get("study"))

    def update(self, dt, mood, move):
        self.t += dt
        now = time.time()
        if now - self.extra_t > 0.3:
            self.extra_t = now
            self.study = False
            self._read_extra()
        st = self.status.upper()
        if "LISTENING" in st and "LISTENING" not in self.was_status:
            self.woke_at = now
        self.was_status = st
        low = self.msg.lower()
        talking = now - self.msg_at < min(12.0, 1.0 + len(self.msg) / 14.0) and mood != "sleep"
        if now < self.poke_until:
            e, m = self.poke
        else:
            if mood == "sleep":
                e = "sleepy"
            elif mood == "launching":
                e = "surprised"
            elif mood == "working":
                e = "thinking"
            elif talking and any(w in low for w in ANGRY):
                e = "angry"
            elif talking and getattr(self, "study", False):
                e = "confident"
            elif talking and low.strip().startswith(DONE):
                e = "excited"
            elif talking:
                e = "happy"
            elif now - self.woke_at < 1.4:
                e = "surprised"
            elif "LISTENING" in st and now - self.woke_at < 10:
                e = "curious"
            elif mood == "flying":
                e = "excited"
            else:
                e = "happy"
            m = MOTION[e]
            if e == "happy":
                if talking:
                    m = "talk"
                else:
                    idle = now - self.idle_since
                    if idle > 120:
                        e, m = "sleepy", "sleep"
                    elif idle > 25:
                        m = "sit"
            else:
                self.idle_since = now
            if talking:
                self.idle_since = now
        if e != self.expr:
            self.expr = e
        self.motion = m

    def render(self):
        t, m = self.t, self.motion
        dx = dy = rot = 0.0
        sx = sy = 1.0
        S = self.size
        if m == "float":
            dy = -math.sin(t * 2.0) * 0.035 * S
        elif m == "talk":
            dy = -abs(math.sin(t * 7.5)) * 0.03 * S
            sx = sy = 1 + abs(math.sin(t * 7.5)) * 0.02
        elif m == "sleep":
            dy = 0.07 * S + math.sin(t * 1.4) * 0.01 * S
            rot = 7 + math.sin(t * 1.4)
            sx = sy = 0.95
        elif m == "sit":
            dy = 0.085 * S + math.sin(t * 1.7) * 0.006 * S
            sy, sx = 0.92, 1.03
        elif m == "bounce":
            ph = (t * 1.35) % 1.0
            dy = -abs(math.sin(ph * math.pi)) * 0.11 * S
            sx, sy = (1.05, 0.94) if ph < 0.08 else (1.0, 1.0)
        elif m == "shake":
            dx = math.sin(t * 40) * 0.03 * S
            rot = math.sin(t * 40) * 2
        elif m == "pop":
            k = 1 + 0.08 * math.exp(-((t * 3) % 3)) * math.cos(t * 12)
            sx = sy = k
            dy = -math.sin(t * 2.0) * 0.03 * S
        elif m == "sway":
            rot = math.sin(t * 2.6) * 3
            dy = -0.015 * S
        elif m == "tilt":
            rot = math.sin(t * 2.2) * 7
            dx = math.sin(t * 2.2) * 0.02 * S
        elif m == "proud":
            sx = sy = 1.03 + math.sin(t * 2.4) * 0.012
            rot = math.sin(t * 2.4) * 1.2
            dy = -0.02 * S
        elif m == "hop":
            dy = -abs(math.sin(t * 4.5)) * 0.14 * S
        im = self.frames[self.expr]
        nw, nh = max(8, int(self.fw * sx)), max(8, int(S * sy))
        key = (self.expr, nw, nh, round(rot * 2) / 2)
        out = self.cache.get(key)
        if out is None:
            if (nw, nh) != im.size:
                im = im.resize((nw, nh), Image.BILINEAR)
            if abs(rot) > 0.3:
                im = im.rotate(key[3], resample=Image.BILINEAR, expand=True)
            out = hard_edge(np.array(im))
            if len(self.cache) > 400:
                self.cache.clear()
            self.cache[key] = out
        ih, iw = out.shape[:2]
        if iw > self.w or ih > self.h:                  # never bigger than the window
            k = min(self.w / iw, self.h / ih)
            out = hard_edge(np.array(Image.fromarray(out).resize((max(1, int(iw * k)), max(1, int(ih * k))), Image.BILINEAR)))
            ih, iw = out.shape[:2]
        # feet rest on a floor line near the bottom; rotation grows the box, so centre on the original height
        floor = self.h - FLOOR * S
        x = int(round((self.w - iw) / 2 + dx))
        y = int(round(floor - nh - (ih - nh) / 2 + dy))
        x = min(max(x, 0), self.w - iw)
        y = min(max(y, 0), self.h - ih)
        canvas = np.empty((self.h, self.w, 3), np.uint8)
        canvas[:] = KEY_RGB
        m = out[..., 3] > 0
        region = canvas[y:y + ih, x:x + iw]
        region[m] = out[..., :3][m]
        return canvas


HEAD_H = 1.36      # window height = frame height x this (room for hop / pop above, sit / sleep below)
HEAD_W = 1.30      # window width  = frame width  x this (room for shake / tilt / pop)
FLOOR = 0.12       # gap under the feet, in frame heights
OUTLINE = (10, 14, 20)
_K3 = np.ones((3, 3), np.uint8)


def hard_edge(a):
    """Soft RGBA cut-out -> hard alpha (Tk can only cut out one exact colour) with a 1 px dark outline,
    so the edge looks clean on any wallpaper. Never uses the see-through colour inside the picture."""
    import cv2
    a = a.copy()
    mask = (a[..., 3] > 110).astype(np.uint8)
    ring = (cv2.dilate(mask, _K3) > 0) & (mask == 0)
    a[ring, :3] = OUTLINE
    full = (mask > 0) | ring
    a[..., 3] = np.where(full, 255, 0).astype(np.uint8)
    key = full & np.all(a[..., :3] == np.array(KEY_RGB, np.uint8), axis=2)
    a[key, 2] = (KEY_RGB[2] + 1) % 256
    return a


def window_size(scale, who="boy", robot_height=120):
    """Desktop pet window (w, h) for a robot about robot_height px tall at 100 % scaling."""
    try:
        im = Image.open(PETS / f"{who}_{EXPR[0]}.png")
        aspect = im.width / im.height
    except Exception:
        aspect = 1.0
    S = robot_height * scale
    return int(round(S * aspect * HEAD_W)) + 2, int(round(S * HEAD_H)) + 2


def ask_choice(root=None):
    """Small window before JARVIS starts: BOY / GIRL robot or the classic DRAGON."""
    import tkinter as tk
    own = root is None
    win = tk.Tk() if own else tk.Toplevel(root)
    win.title("Choose your J.A.R.V.I.S.")
    win.configure(bg="#050b12")
    win.attributes("-topmost", True)
    win.resizable(False, False)
    tk.Label(win, text="CHOOSE YOUR J.A.R.V.I.S.", fg="#4fe3ff", bg="#050b12",
             font=("Segoe UI", 16, "bold")).pack(pady=(14, 2))
    tk.Label(win, text="Pick the robot for your desktop. Change it later from its right-click menu\n"
                       "or by saying “change my pet”.", fg="#b9dbe8", bg="#050b12", font=("Segoe UI", 10)).pack(pady=(0, 10))
    row = tk.Frame(win, bg="#050b12")
    row.pack(padx=14, pady=(0, 14))
    picked = {"pet": ""}
    keep = []

    def pick(p):
        picked["pet"] = p
        set_choice(p)
        win.destroy() if own else win.destroy()

    for p, title in (("boy", "BOY ROBOT"), ("girl", "GIRL ROBOT"), ("dragon", "CLASSIC DRAGON")):
        f = tk.Frame(row, bg="#0a1a26", highlightbackground="#2aa8c8", highlightthickness=1)
        f.pack(side="left", padx=6)
        if p != "dragon":
            im = Image.open(PETS / f"{p}_happy.png").convert("RGBA").resize((150, 150), Image.LANCZOS)
            bg = Image.new("RGBA", im.size, (10, 26, 38, 255))
            bg.alpha_composite(im)
            ppm = np.array(bg.convert("RGB"))
            photo = tk.PhotoImage(data=b"P6 150 150 255\n" + ppm.tobytes(), format="PPM")
            keep.append(photo)
            b = tk.Button(f, image=photo, bg="#0a1a26", activebackground="#12324a", bd=0, cursor="hand2",
                          command=lambda p=p: pick(p))
        else:
            b = tk.Button(f, text="🐉", font=("Segoe UI Emoji", 64), width=3, fg="#ff4040", bg="#0a1a26",
                          activebackground="#12324a", bd=0, cursor="hand2", command=lambda p=p: pick(p))
        b.pack(padx=6, pady=6)
        tk.Button(f, text=title, fg="#4fe3ff", bg="#0a1a26", activebackground="#12324a", bd=0,
                  font=("Segoe UI", 10, "bold"), cursor="hand2", command=lambda p=p: pick(p)).pack(pady=(0, 8))
    win.update_idletasks()
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    win.geometry(f"+{(sw - win.winfo_width()) // 2}+{(sh - win.winfo_height()) // 3}")
    win.focus_force()
    if own:
        win.mainloop()
    else:
        win.grab_set()
        root.wait_window(win)
    return picked["pet"] or get_choice() or "dragon"
