"""STRING_V113: music mode. The camera fills the screen. The owner's own plan:
  both hands pinch (thumb + pointing finger)  -> a new string hangs between them; open the fingers and it stays
  both hands pinch on a string that is there  -> stretch it: longer = higher (C4 ... C6), one end higher = the sharp
  ONE hand, thumb + index + middle on a string -> pick it up and throw it into the dustbin (upper right corner)
  open palm held still, then moved            -> wipes away the strings it touches
  pointing finger up and down                 -> strums. Quick = loud
  finger rests on a button                    -> GUITAR (six real strings with chords) / MY STRINGS, HOW IT WORKS, SETTINGS (instruments)
Its own program, so JARVIS stays quick. Words from the main program: guitar, synth, clear, undo, up, down, octave up, octave down, normal, real, mine, how, settings, page off, chord Em, any instrument, close. The pictures are never saved or sent."""
import math, os, sys, threading, time
os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")      # the camera opens in a moment instead of many seconds
from pathlib import Path
import cv2
import numpy as np

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import music_sound as M
import music_screens as G                    # buttons, chords, How It Works, Settings

W, H = 1280, 720
SCALE = [60, 62, 64, 65, 67, 69, 71, 72, 74, 76, 77, 79, 81, 83, 84]      # C4 D E F G A B C5 ... C6
NEAR, FAR = .10, .78                         # shortest and longest string, as a part of the picture's width
TILT = math.radians(20)
TOUCH, OPEN = .42, .58                       # thumb to fingertip, measured in palms: closed, open again
BIN = (W - 250, 0, W, 170)                   # the dustbin, shown while a string is carried
REAL = [(40, "E"), (45, "A"), (50, "D"), (55, "G"), (59, "B"), (64, "e")]      # the six open strings of a guitar, thickest on top as the player sees them


inside = G.inside


class Smooth:
    """steady while the hand rests, quick when it moves (one-euro filter)"""
    def __init__(self):
        self.x = None

    def __call__(self, x, t):
        x = np.asarray(x, float)
        if self.x is None or t - self.t > .3:
            self.x, self.dx, self.t = x, np.zeros_like(x), t; return x
        dt = max(1e-3, t - self.t); al = lambda c: 1 / (1 + 1 / (2 * math.pi * c * dt))
        self.dx += al(1.5) * ((x - self.x) / dt - self.dx)
        self.x = self.x + al(1.6 + .012 * float(np.linalg.norm(self.dx))) * (x - self.x); self.t = t
        return self.x


MOST = 12


def sign(h):
    """what a hand shows, judged in space: pinch, three, palm, point or nothing"""
    d = math.dist; palm = max(1e-6, d(h[0], h[9])); q = [d(h[4], h[i]) / palm for i in (8, 12, 16)]
    out = [d(h[i], h[0]) > d(h[i - 2], h[0]) * k for i, k in ((8, 1.0), (12, 1.12), (16, 1.12), (20, 1.10))]
    if q[0] < .50 and q[1] < .42 and min(d(h[8], h[0]), d(h[12], h[0])) > .92 * palm:      # fingers tucked into the palm do not count
        return "three", q
    if q[0] < TOUCH and d(h[8], h[0]) > .8 * palm:
        return "pinch", q
    if all(out) and q[0] > .75 and d(h[8], h[20]) / palm > .55:
        return "palm", q
    return ("point" if out[0] else ""), q


class Strings:
    """hands in, music out. No camera and no window in here, so it can be tested alone."""
    def __init__(self, player):
        self.p, self.fixed, self.n = player, [], 0                  # fixed: {"a", "b", "note", "key", "hit", "loud"}
        self.tips, self.full, self.shift = [], 0.0, 0               # shift = the pitch of the whole guitar in half steps
        self.two = self.three = self.rest = None                    # what is going on: both hands pinch, three fingers carry, a finger rests on the button
        self.wipe, self.seen, self.count = None, [], {"made": 0, "stretched": 0, "thrown": 0, "wiped": 0}
        self.both, self.real, self.quiet, self.grip = 0, False, 0.0, None
        self.guitar = [{"a": np.array([300.0, 184 + i * 66]), "b": np.array([W - 50.0, 184 + i * 66]), "note": m, "open": m, "fret": 0, "key": 100 + i, "hit": 0.0, "loud": 0.0, "name": n} for i, (m, n) in enumerate(REAL)]

        self.page, self.choose, self.chord, self.pad = None, None, "OPEN", None      # page = how / set; choose = a new instrument for the program

    def set_chord(self, n):
        self.chord = n
        for f, k in zip(self.guitar, G.CHORDS[n]):
            f["fret"], f["note"] = k, f["open"] + max(0, k)

    def press(self, n, t=0.0):
        """a button was pressed"""
        if n == "mode":
            self.mode(not self.real)
        elif n in ("how", "set", "close"):
            self.page = None if n in ("close", self.page) else n; self.two = self.three = self.wipe = None; self.tips = []
        elif n in ("pitch up", "pitch down"):
            self.pitch(n[6:])
        elif n in M.SOUNDS:
            self.choose, self.page, self.tips = n, None, []

    def targets(self):
        return G.HOW if self.page == "how" else G.SET if self.page == "set" else G.MAIN

    def pressing(self, hands, signs, t):
        """a finger that rests on a button; a picture without the hand does not matter"""
        n = next((i for h, (k, _) in zip(hands, signs) if k == "point" or self.page and k for i, b in self.targets().items() if inside(h[8], b)), None)
        c = self.rest
        if n is None:
            if c and t - c["seen"] > .15:
                self.rest = None
            return
        if c is None or c["id"] != n:
            self.rest = {"id": n, "t": t, "seen": t, "done": False}; return
        c["seen"] = t
        if not c["done"] and t - c["t"] > G.HOLD:
            c["done"] = True; self.press(n, t)
            if n.startswith("pitch"):                              # goes on while the finger stays
                c["done"], c["t"] = False, t - G.HOLD * .3

    @property
    def now(self):
        return self.guitar if self.real else self.fixed

    def clear(self, last=False):
        self.fixed = self.fixed[:-1] if last else []; self.two = self.three = None
        if not last:
            self.p.mute()

    def mode(self, real):
        self.real, self.two, self.three, self.wipe, self.tips = real, None, None, None, []; self.p.mute()

    def pitch(self, word):
        self.shift = 0 if word == "normal" else max(-12, min(12, self.shift + {"up": 1, "down": -1, "octave up": 12, "octave down": -12}[word]))
        for i, f in enumerate(sorted(self.now, key=lambda f: f["note"])):        # the new pitch is heard at once
            self.p.pluck(f["note"] + self.shift, .5, f["key"], wait=i * .05)

    def order(self, w):
        """words of the main program"""
        if w in ("clear", "undo"):
            self.clear(w == "undo")
        elif w in ("real", "mine"):
            self.mode(w == "real")
        elif w in ("up", "down", "octave up", "octave down", "normal"):
            self.pitch(w)
        elif w in M.SOUNDS:
            self.press(w)
        elif w in ("how", "settings", "page off"):
            self.page = {"how": "how", "settings": "set"}.get(w); self.two = self.three = self.wipe = None
        elif w.startswith("chord ") and w[6:] in G.CHORDS:
            self.page = None
            if not self.real:
                self.mode(True)
            self.set_chord(w[6:])

    def tune(self, a, b, idx, sharp):
        """the note of a string from its length and its slope"""
        L, dx, dy = math.hypot(a[0] - b[0], a[1] - b[1]), abs(b[0] - a[0]), abs(b[1] - a[1])
        want = (L / W - NEAR) / (FAR - NEAR) * (len(SCALE) - 1)
        if abs(want - idx) > .68:                                  # stays on a note until the next one is clearly nearer
            idx = int(min(len(SCALE) - 1, max(0, round(want))))
        sharp = math.atan2(dy, max(1.0, dx)) > TILT * (.75 if sharp else 1)
        return idx, sharp, SCALE[idx] + (1 if sharp and M.NAMES[SCALE[idx] % 12] not in "EB" else 0)

    def near(self, p, most):
        """the string next to a point, or None"""
        best = None
        for s in self.fixed:
            u = s["b"] - s["a"]; k = min(1, max(0, float((p - s["a"]) @ u) / max(1.0, float(u @ u)))); away = float(np.hypot(*(p - (s["a"] + u * k))))
            if away < most and (best is None or away < best[0]):
                best = (away, s)
        return best and best[1]

    def feed(self, hands, t, world=None):
        """hands = [21 x (x, y) in picture points], any order; world = the same points in space (metres). Returns the notes that were touched"""
        w = world or hands
        order = sorted(range(len(hands)), key=lambda i: hands[i][9][0]); hands = [hands[i] for i in order]
        signs = [sign(w[i]) for i in order]
        self.seen = [(k, np.array(h[8] if k == "point" else h[9] if k == "palm" else self.spot(h, k), float)) for h, (k, _) in zip(hands, signs)]
        busy = self.two or self.three or self.wipe and self.wipe["on"]
        if not busy:
            self.pressing(hands, signs, t)
        if self.page:
            return []
        if self.real:
            return self.play_guitar(hands, signs, t)
        if self.both_hands(hands, signs, t) or self.carry(hands, signs, t):
            self.tips, self.wipe, self.quiet = [], None, t + .15
            return []
        if self.palm(hands, signs, t):
            return []
        if t < self.quiet:                                         # fingers that just let go do not play
            return []
        return self.strum([h[8] for h, (k, _) in zip(hands, signs) if k in ("point", "pinch") and not any(inside(h[8], b) for b in G.MAIN.values())], t)

    def play_guitar(self, hands, signs, t):
        """one hand touches the chords on the left, the other strums; an open hand may strum too"""
        tips = [h[8] for h, (k, _) in zip(hands, signs) if k]
        n = next((n for p in tips for n, b in G.PADS.items() if inside(p, b)), None)
        if n is None or self.pad is None or self.pad[0] != n:
            self.pad = [n, t] if n else None
        elif t - self.pad[1] > .06 and n != self.chord:            # two pictures on the same chord
            self.set_chord(n)
        return self.strum([p for p in tips if p[0] > 235 and not inside(p, G.MAIN["set"])], t)

    @staticmethod
    def spot(h, k):
        """the point where the fingers meet"""
        i = (4, 8, 12) if k == "three" else (4, 8)
        return [sum(h[j][0] for j in i) / len(i), sum(h[j][1] for j in i) / len(i)]

    # ---- both hands pinch: a new string, or an old one is stretched
    def both_hands(self, hands, signs, t):
        c = self.two
        if self.three:                                             # one hand carries a string: the other one cannot disturb it
            g = self.three
            late = len(hands) == 2 and all(k in ("pinch", "three") for k, _ in signs) and t - g["t0"] < .9 and float(np.hypot(*(g["at"] - g["from"]))) < 45
            if not late or any(self.near(np.array(self.spot(h, "pinch"), float), 60) is not g["s"] for h in hands):
                return False
            g["s"]["a"], g["s"]["b"] = g["a"], g["b"]; self.three, self.both = None, 0      # the second hand closed a little later on the same string: a stretch
        if c is None:
            self.both = self.both + 1 if len(hands) == 2 and all(k in ("pinch", "three") for k, _ in signs) else 0      # with two hands the middle finger may come along
            if self.both == 1:
                self.began = [np.array(self.spot(h, "pinch"), float) for h in hands]
            if self.both < 3:                                      # three pictures in a row: not by accident
                return False
            p = [np.array(self.spot(h, "pinch"), float) for h in hands]; self.both = 0
            s = [self.near(x, 48) for x in p]
            old = s[0] if s[0] is not None and s[0] is s[1] else None
            if old:                                                # one hand on each side of it: hands that start close together make a new one
                u = old["b"] - old["a"]; k = sorted(float((x - old["a"]) @ u) / max(1.0, float(u @ u)) for x in self.began)
                old = old if k[0] < .36 and k[1] > .64 else None
            i = min(range(len(SCALE)), key=lambda i: abs(SCALE[i] - old["note"]) + (SCALE[i] > old["note"]) * .5) if old else 0
            self.two = c = {"old": old, "from": p, "a0": old["a"].copy() if old else None, "b0": old["b"].copy() if old else None, "f": [Smooth(), Smooth()], "idx": i,
                            "sharp": bool(old) and SCALE[i] != old["note"], "past": [], "t": t, "note": old["note"] if old else 60, "ends": p}
        if len(hands) == 2:
            c["t"] = t; q = max(x[1][0] for x in signs)
            if q < OPEN:
                p = [f(self.spot(h, "pinch"), t) for f, h in zip(c["f"], hands)]
                a, b = (c["a0"] + p[0] - c["from"][0], c["b0"] + p[1] - c["from"][1]) if c["old"] else p
                c["idx"], c["sharp"], note = self.tune(a, b, c["idx"], c["sharp"])
                c["past"] = c["past"][-9:] + [(q, np.array(a, float), np.array(b, float), note)]
                if c["old"]:
                    s = c["old"]; s["a"], s["b"] = c["past"][-1][1:3]
                    if note != s["note"]:
                        s["note"], s["hit"], s["loud"] = note, t, .4; self.p.pluck(note + self.shift, .4, s["key"])
                c["ends"], c["note"] = (a, b), note
                return True
        elif t - c["t"] < .25:                                     # a hand was not seen for a moment
            return True
        # let go: the string stays where it was while the fingers were still closed
        self.two = None
        if c["past"]:
            low = min(x[0] for x in c["past"]); _, a, b, note = [x for x in c["past"] if x[0] <= max(low + .07, TOUCH * .8)][-1]
            if c["old"]:
                c["old"].update(a=a, b=b, note=note); self.count["stretched"] += 1
            elif len(self.fixed) >= MOST:
                self.full = t
            elif math.dist(a, b) > NEAR * W * .6:
                self.n += 1; self.count["made"] += 1
                self.fixed.append({"a": a, "b": b, "note": note, "key": self.n, "hit": t, "loud": .6}); self.p.pluck(note + self.shift, .6, self.n)
        return True

    # ---- thumb, index and middle finger carry a string to the dustbin
    def carry(self, hands, signs, t):
        c = self.three
        if c is None:
            for h, (k, _) in zip(hands, signs):
                if k == "three":
                    p = np.array(self.spot(h, k), float); s = self.near(p, 62)
                    if self.grip is None or float(np.hypot(*(p - self.grip[1]))) > 45 or t - self.grip[2] > .2:
                        self.grip = [t, p, t]                      # held for a moment: a hand that plays never does that
                    self.grip[2] = t
                    if s and t - self.grip[0] > (.4 if sum(q[0] < OPEN for _, q in signs) > 1 else .22):      # the second hand is closing too: then it is a stretch
                        self.grip = None
                        self.three = {"s": s, "from": p, "a": s["a"].copy(), "b": s["b"].copy(), "at": p, "t": t, "t0": t, "n": 1, "v": np.zeros(2), "f": Smooth()}
                        return True
            return False
        s = c["s"]
        one = min(((np.array(self.spot(h, "three"), float), q) for h, (_, q) in zip(hands, signs)), key=lambda x: float(np.hypot(*(x[0] - c["at"]))), default=None)
        if one and max(one[1][:2]) < OPEN * 1.1:                   # both fingers still hold it
            p = c["f"](one[0], t); dt = max(.015, t - c["t"])
            c["v"] = c["v"] * .5 + (p - c["at"]) / dt * .5; c["at"], c["t"] = p, t; c["n"] += 1
            s["a"], s["b"] = c["a"] + p - c["from"], c["b"] + p - c["from"]
            return True
        if one is None and t - c["t"] < .3:
            return True
        self.three = None; goal = c["at"] + c["v"] * .22            # thrown: it flies on a little
        if c["n"] > 3 and (inside(c["at"], BIN) or inside(np.clip(goal, 0, (W, H)), BIN)):
            self.fixed = [x for x in self.fixed if x is not s]; self.count["thrown"] += 1
        return True

    # ---- the open palm wipes
    def palm(self, hands, signs, t):
        p = next((np.array(h[9], float) for h, (k, _) in zip(hands, signs) if k == "palm"), None); c = self.wipe
        if p is None:
            if c and t - c["t"] > .2:
                self.wipe = None
            return bool(c and c["on"] and self.wipe)
        if c is None or not c["on"] and float(np.hypot(*(p - c["from"]))) > 70:      # first held still: a waving hand wipes nothing
            self.wipe = {"from": p, "since": t, "t": t, "at": p, "on": False}; return False
        was, c["at"], c["t"] = c["at"], p, t
        if not c["on"]:
            c["on"] = t - c["since"] > .5
            return False
        self.tips = []
        for k in np.linspace(0, 1, 6):
            while (s := self.near(was + (p - was) * k, 46)) is not None:
                self.fixed = [x for x in self.fixed if x is not s]; self.count["wiped"] += 1
        return True

    def strum(self, now, t):
        """a fingertip that goes from one side of a string to the other touches it"""
        self.tips = [x for x in self.tips if t - x["t"] < .3]; got, free = [], list(self.tips)
        for p in now:
            p = np.array(p, float); old = min(free, key=lambda x: np.hypot(*(x["p"] - p)), default=None)
            if old is None or len(now) > 1 and np.hypot(*(old["p"] - p)) > W * .35:
                self.tips.append({"p": p, "t": t, "side": {}}); old = self.tips[-1]
            else:
                free = [x for x in free if x is not old]
            dt = max(.015, t - old["t"]); speed = float(np.hypot(*(p - old["p"]))) / H / dt
            for s in self.now:
                if s.get("fret", 0) < 0:                          # not played in this chord
                    continue
                u = s["b"] - s["a"]; L = max(1.0, float(np.hypot(*u))); u = u / L; far = float(u[0] * (p - s["a"])[1] - u[1] * (p - s["a"])[0])
                if abs(far) < 7:                                   # on the string: wait until it is clearly on one side
                    continue
                was = old["side"].get(s["key"]); old["side"][s["key"]] = (far, p)
                if was and (was[0] > 0) != (far > 0):
                    k = abs(was[0]) / (abs(was[0]) + abs(far)); x = was[1] + (p - was[1]) * k; along = float((x - s["a"]) @ u) / L
                    if -.03 <= along <= 1.03 and t - s["hit"] > .03:
                        s["hit"], s["loud"] = t, min(1.0, .35 + speed * .16); got.append((k, s))
            old["p"], old["t"] = p, t
        got.sort(key=lambda x: x[0])
        for k, s in got:                                           # several strings in one picture: one after the other, as on a guitar
            self.p.pluck(s["note"] + self.shift, s["loud"], s["key"], wait=k * .03 if len(got) > 1 else 0)
        return [M.name(s["note"] + self.shift) for _, s in got]


# ------------------------------------------------------------------ the picture
import three_council as C                    # fonts and glowing writing
COL = {"guitar": (60, 170, 255), "synth": (255, 190, 40)}


TONES = [(80, 80, 255), (60, 150, 255), (60, 220, 255), (110, 255, 150), (235, 230, 70), (255, 160, 70), (255, 110, 200)]      # C D E F G A B


def tone(m):
    return TONES["CDEFGAB".index(M.NAMES[m % 12][0])]


def line(im, glow, a, b, c, amp, t, thick):
    k = np.linspace(0, 1, 80); u = (b - a) / max(1.0, float(np.hypot(*(b - a)))); nrm = np.array([-u[1], u[0]])
    wob = np.sin(k * np.pi) * np.sin(t * 58) * .6 + np.sin(k * 2 * np.pi) * np.sin(t * 83) * .3 + np.sin(k * 3 * np.pi) * np.sin(t * 101) * .2
    pts = a + (b - a) * k[:, None] + nrm * (wob * amp)[:, None]
    cv2.polylines(glow, [(pts / 4).astype(np.int32)], False, tuple(int(v * min(1, .45 + amp / 25)) for v in c), 3, cv2.LINE_AA)
    cv2.polylines(im, [pts.astype(np.int32)], False, c, thick + 3, cv2.LINE_AA); cv2.polylines(im, [pts.astype(np.int32)], False, (255, 255, 255), max(1, thick // 2), cv2.LINE_AA)


def big_note(im, note, x, y, size, c):
    C.put(im, C.label(M.name(note), size, c, True), x, y); C.put(im, C.label(f"{M.freq(note):.0f} Hz", 34, (210, 210, 210)), x, y + size * .655)


def draw(cam, s, t, sound, hint):
    if s.page:
        im = cam.copy(); (G.how(im, s, t) if s.page == "how" else G.settings(im, s, t, sound))
        for k, p in s.seen:
            if k: cv2.circle(im, (int(p[0]), int(p[1])), 14, (120, 255, 160), 3, cv2.LINE_AA)
        return im
    im = cv2.convertScaleAbs(cam, alpha=.62); glow = np.zeros((H // 4, W // 4, 3), np.uint8); c0 = COL.get(sound, (90, 220, 190))
    if not s.real:                                                                 # all the notes, along the bottom
        n, x0, x1 = len(SCALE), 90, W - 90; im[H - 74:] = cv2.convertScaleAbs(im[H - 74:], alpha=.35); used = {f["note"] for f in s.fixed}
        for i, m in enumerate(SCALE):
            x = int(x0 + (x1 - x0) * i / (n - 1)); on = s.two is not None and i == s.two["idx"]; c = tone(m) if on or m in used else (150, 150, 150)
            cv2.line(im, (x, H - 70), (x, H - (52 if on else 60)), c, 3 if on or m in used else 1, cv2.LINE_AA)
            C.put(im, C.label(M.name(m + s.shift), 44 if on else 30, c if on or m in used else (170, 170, 170), on), x, H - (56 if on else 50))
    C.put(im, C.label("G U I T A R" if s.real else "M U S I C   S T R I N G S", 28, (190, 190, 190)), W / 2, 8)
    for i, f in enumerate(s.now):
        q = t - f["hit"]; amp = f["loud"] * 16 * math.exp(-q * 2.2) if q >= 0 else 0; c = tone(f["note"])
        if s.real:                                                                 # thick bronze strings above, thin steel ones below
            c = (90, 170, 215) if i < 3 else (215, 215, 215); c = tuple(int(v * (.3 if f["fret"] < 0 else 1) + (255 - v) * min(1, amp / 12)) for v in c); line(im, glow, f["a"], f["b"], c, amp, t + i, 8 - i)
        else:
            line(im, glow, f["a"], f["b"], c, amp, t + f["key"], 3 if f["note"] > 72 else 5)
            for e in (f["a"], f["b"]):
                cv2.circle(im, (int(e[0]), int(e[1])), 7, c, -1, cv2.LINE_AA)
    if s.two and not s.two["old"]:
        a, b = s.two["ends"]; line(im, glow, np.array(a, float), np.array(b, float), tone(s.two["note"]), 0, t, 5)
    for k, p in s.seen:                                                            # what JARVIS sees each hand doing
        c = {"pinch": (120, 255, 160), "three": (90, 90, 255), "palm": (255, 255, 255), "point": (255, 255, 255)}.get(k)
        if c and k != "palm":
            cv2.circle(glow, (int(p[0] / 4), int(p[1] / 4)), 6, c, -1, cv2.LINE_AA); cv2.circle(im, (int(p[0]), int(p[1])), 9 if k == "point" else 15, c, 2 if k == "point" else 4, cv2.LINE_AA)
    im = cv2.add(im, cv2.resize(cv2.GaussianBlur(glow, (0, 0), 5), (W, H)), dtype=cv2.CV_8U)
    for f in s.now:                                                                # its note, at the end of each string
        m = f["a"] - (52, 0) if f["a"][0] > 100 else f["b"] + (52, 0); big = t - f["hit"] < .18
        C.put(im, C.label("x" if f.get("fret", 0) < 0 else M.name(f["note"] + s.shift), 62 if big else 50, (255, 255, 255) if big else (190, 215, 235) if s.real else tone(f["note"]), True), m[0], m[1] - (36 if big else 29))
    if s.two:
        a, b = s.two["ends"]; m = (np.array(a) + b) / 2; big_note(im, s.two["note"] + s.shift, min(W - 90, max(90, m[0])), m[1] - 142 if m[1] > 230 else m[1] + 24, 150, (255, 255, 255))
    if s.wipe:
        p = tuple(int(v) for v in s.wipe["at"]); k = 1 if s.wipe["on"] else min(1, (t - s.wipe["since"]) / .5)
        cv2.circle(im, p, 62, (200, 200, 200), 2, cv2.LINE_AA); cv2.ellipse(im, p, (62, 62), -90, 0, int(360 * k), (90, 90, 255) if s.wipe["on"] else (120, 255, 160), 6, cv2.LINE_AA)
    G.buttons(im, s, t, c0)
    if s.real:
        G.pads(im, s); G.small_guitar(im, s, t)
    if s.three:
        x, y, x2, y2 = BIN; on = inside(s.three["at"], BIN); c = (60, 60, 255) if on else (160, 160, 210); im[y:y2, x:] = cv2.convertScaleAbs(im[y:y2, x:], alpha=.4); m = (x + x2) // 2
        if on: im[y:y2, x:, 2] = cv2.add(im[y:y2, x:, 2], 80).reshape(y2 - y, x2 - x)
        cv2.rectangle(im, (x, y + 3), (x2 - 3, y2), c, 3); cv2.rectangle(im, (m - 22, 62), (m + 22, 112), c, 3); cv2.line(im, (m - 31, 54), (m + 31, 54), c, 4); cv2.line(im, (m - 10, 45), (m + 10, 45), c, 4)
        for v in (-10, 0, 10): cv2.line(im, (m + v, 72), (m + v, 102), c, 2)
        C.put(im, C.label("LET GO" if on else "DUSTBIN", 28, c, True), m, 120)
    else:
        C.put(im, C.label(sound.upper(), 30, c0, True), W - 106, 76); C.put(im, C.label(f"PITCH {s.shift:+d}" if s.shift else "PITCH 0", 28, c0 if s.shift else (170, 170, 170)), W - 106, 102)
    if hint:
        C.put(im, C.label(hint, 38, (240, 240, 240)), W / 2, 54)
    return im


def hint(s, t):
    if t - s.full < 2.5: return "12 strings are the most"
    if s.three: return "Throw it into the dustbin"
    if s.two: return "Stretch it, then open your fingers"
    if s.wipe: return "Now wipe over the strings" if s.wipe["on"] else "Hold your palm still"
    if t - max([f["hit"] for f in s.now] + [0]) < 4: return ""
    if s.real: return "Touch a chord on the left, strum with the other hand"
    return "Strum with one finger, or pinch with both hands for a new string" if s.fixed else "Pinch with both hands to make a string"


# ------------------------------------------------------------------ the program
CMD = {"sound": "guitar", "close": False, "do": []}


def read():
    for l in sys.stdin:
        w = l.strip()
        if w == "close":
            break
        elif w:
            CMD["do"].append(w)
    CMD["close"] = True


class Camera:
    """always the newest picture, read in its own thread"""
    def __init__(self):
        self.new, self.f, self.on = threading.Event(), None, True
        for api in (cv2.CAP_MSMF, cv2.CAP_DSHOW):                  # the first gives 30 pictures a second here, the second only 20
            self.cap = cv2.VideoCapture(0, api)
            self.cap.set(3, W); self.cap.set(4, H); self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG")); self.cap.set(5, 30)
            self.ok = self.cap.isOpened() and self.cap.read()[0]
            if self.ok:
                break
            self.cap.release()
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        bad = 0
        while self.on and self.ok:
            ok, f = self.cap.read()
            bad = 0 if ok else bad + 1
            if ok:
                self.f = f; self.new.set()
            elif bad > 60:
                self.ok = False
            else:
                time.sleep(.02)
        self.cap.release()


def fill(f):
    """mirror it and cut it to the shape of the screen"""
    h, w = f.shape[:2]
    if w * H > h * W:
        c = (w - h * W // H) // 2; f = f[:, c:w - c]
    elif w * H < h * W:
        c = (h - w * H // W) // 2; f = f[c:h - c]
    return cv2.flip(f if f.shape[:2] == (H, W) else cv2.resize(f, (W, H)), 1)


def main():
    import ctypes
    say = lambda x: (print(x, flush=True) if sys.stdout else None)
    try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception: pass
    if len(sys.argv) > 1 and sys.argv[1] in M.SOUNDS:
        CMD["sound"] = sys.argv[1]
    threading.Thread(target=read, daemon=True).start()
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    det = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=(BASE / "models" / "hand_landmarker.task").read_bytes()),
          running_mode=vision.RunningMode.VIDEO, num_hands=2, min_hand_detection_confidence=.5, min_hand_presence_confidence=.5, min_tracking_confidence=.5))
    cam = Camera()
    if not cam.ok:
        say("nocamera"); return
    p = M.Player()
    try:
        p.start()
    except Exception as e:
        say("nosound " + repr(e)[:80]); cam.on = False; time.sleep(.3); return
    s, N, gone, ts, t0, ms, shown = Strings(p), "Music String", False, 0, time.time(), [], []
    cv2.namedWindow(N, cv2.WINDOW_NORMAL); cv2.setWindowProperty(N, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN); cv2.setWindowProperty(N, cv2.WND_PROP_TOPMOST, 1)
    cv2.setMouseCallback(N, lambda e, x, y, *_: next((s.press(n) for n, b in s.targets().items() if inside((x, y), b)), None) if e == cv2.EVENT_LBUTTONDOWN else None)      # the mouse works too
    say("ready"); plucked = 0
    while not CMD["close"] and not gone and cam.ok:
        if not cam.new.wait(1):
            continue
        cam.new.clear(); a = time.time(); f = fill(cam.f)
        ts = max(ts + 1, int(a * 1000)); small = cv2.cvtColor(cv2.resize(f, (640, 360), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        r = det.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=small), ts)
        p.sound = CMD["sound"]
        while CMD["do"]:
            s.order(CMD["do"].pop(0))
        if s.choose:                                               # another instrument: three notes to hear it
            CMD["sound"] = p.sound = s.choose; s.choose = None; say("sound " + p.sound); [p.pluck(n + s.shift, .55, 90 + i, wait=i * .14) for i, n in enumerate((60, 64, 67))]
        plucked += len(s.feed([[(k.x * W, k.y * H) for k in h] for h in r.hand_landmarks or []], a, [[(k.x, k.y, k.z) for k in h] for h in r.hand_world_landmarks or []]))
        ms.append((time.time() - a) * 1000)
        cv2.imshow(N, draw(f, s, a, p.sound, hint(s, a))); shown.append(time.time())
        k = cv2.waitKey(1) & 255
        gone = k == 27 or cv2.getWindowProperty(N, cv2.WND_PROP_VISIBLE) < 1
    cam.on = False; p.mute(); time.sleep(.15); p.stop(); cv2.destroyAllWindows()
    say(f"closed {1 / np.median(np.diff(shown)) if len(shown) > 3 else 0:.0f} pictures a second (first after {shown[0] - t0 if shown else 0:.1f} s, slowest gap {max(np.diff(shown[5:]), default=0) * 1000:.0f} ms), {np.median(ms) if ms else 0:.0f} ms to see the hands, {plucked} plucks, {s.count}")
    time.sleep(.2)


if __name__ == "__main__":
    main()
    os._exit(0)
