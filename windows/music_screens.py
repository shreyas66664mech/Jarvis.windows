"""STRING_V113: the screens of music mode: buttons, chords of a real guitar, the small guitar in the corner, How It Works and Settings."""
import math
import cv2, numpy as np
import music_sound as M, three_council as C

W, H = 1280, 720
MAIN = {"mode": (12, 10, 200, 74), "how": (12, 84, 200, 140), "set": (W - 200, 10, W - 12, 74)}      # the finger rests on them
# the frets of the chords on the strings E A D G B e; -1 = this string is not played
CHORDS = {"C": (-1, 3, 2, 0, 1, 0), "D": (-1, -1, 0, 2, 3, 2), "E": (0, 2, 2, 1, 0, 0), "F": (1, 3, 3, 2, 1, 1), "G": (3, 2, 0, 0, 0, 3), "A": (-1, 0, 2, 2, 2, 0),
          "Am": (-1, 0, 2, 2, 1, 0), "Bm": (-1, 2, 4, 4, 3, 2), "Dm": (-1, -1, 0, 2, 3, 1), "Em": (0, 2, 2, 0, 0, 0), "B7": (-1, 2, 1, 2, 0, 2), "OPEN": (0, 0, 0, 0, 0, 0)}
PADS = {n: (12 + 97 * (i % 2), 156 + 92 * (i // 2), 12 + 97 * (i % 2) + 91, 156 + 92 * (i // 2) + 84) for i, n in enumerate(("C", "Am", "D", "Bm", "E", "Dm", "F", "Em", "G", "B7", "A", "OPEN"))}
SET = {n: (90 + 280 * (i % 4), 150 + 122 * (i // 4), 90 + 280 * (i % 4) + 260, 150 + 122 * (i // 4) + 104) for i, n in enumerate(M.SOUNDS)}
SET |= {"pitch down": (90, 570, 260, 660), "pitch up": (480, 570, 650, 660), "close": (930, 570, 1190, 660)}
HOW = {"close": (W - 200, 10, W - 12, 74)}
HOLD = .8


def inside(p, box):
    return box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]


def long_name(n):
    return "Open strings" if n == "OPEN" else n[0] + (" minor" if n.endswith("m") else " seven" if n.endswith("7") else " major")


def frame(im, b, c, k=0.0, dark=.4, thick=2):
    x, y, x2, y2 = b; p = im[y:y2, x:x2]; p[:] = cv2.convertScaleAbs(p, alpha=dark)
    if k > 0:                                                      # fills while the finger rests
        q = p[:, :max(1, int((x2 - x) * min(1, k)))]; q[:] = cv2.add(q, np.full_like(q, 95))
    cv2.rectangle(im, (x, y), (x2, y2), c, thick, cv2.LINE_AA)


def text(im, t, x, y, size, c=(255, 255, 255), bold=False):
    """x = the left side"""
    a = C.label(t, size, c, bold); C.put(im, a, x - 14 + a.shape[1] / 2, y - 7)


def middle(im, t, b, size, c=(255, 255, 255), bold=True):
    a = C.label(t, size, c, bold); C.put(im, a, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2 - a.shape[0] / 2 + 3)


def wait(s, n, t):
    return min(1, (t - s.rest["t"]) / HOLD) if s.rest and s.rest["id"] == n and not s.rest["done"] else 0


def buttons(im, s, t, c):
    for n, x in (("mode", "MY STRINGS" if s.real else "GUITAR"), ("how", "HOW IT WORKS"), ("set", "SETTINGS")):
        if n == "set" and s.three:                                 # the dustbin stands there now
            continue
        b = MAIN[n]; frame(im, b, c if n == "mode" else (190, 190, 190), wait(s, n, t)); middle(im, x, b, 34 if n != "how" else 28)


# ---- guitar: chords and the small guitar that shows what the hands do
def pads(im, s):
    for n, b in PADS.items():
        on = n == s.chord; c = (120, 255, 160) if on else (90, 170, 235) if n.endswith("m") else (200, 200, 200)
        frame(im, b, c, 0, .4, 3 if on else 1)
        if on:
            p = im[b[1]:b[3], b[0]:b[2]]; p[:] = cv2.add(p, np.full_like(p, (30, 90, 45)))
        middle(im, n, b, 46 if len(n) < 3 else 28, (255, 255, 255) if on else c)


_g = {}
GX, GY = 760, 548                                                  # the small guitar: 508 x 164 points


def _guitar():
    if not _g:
        im = np.zeros((164, 508, 3), np.uint8); mask = np.zeros((164, 508), np.uint8); L = cv2.LINE_AA
        def both(f, c): f(im, c); f(mask, 255)
        for r, c in ((0, (28, 62, 120)), (5, (60, 125, 205))):     # the body, with a dark edge
            both(lambda a, k: cv2.ellipse(a, (432, 82), (74 - r, 78 - r), 0, 0, 360, k, -1, L), c); both(lambda a, k: cv2.ellipse(a, (338, 82), (56 - r, 60 - r), 0, 0, 360, k, -1, L), c); both(lambda a, k: cv2.rectangle(a, (340, 34 + r), (420, 130 - r), k, -1), c)
        cv2.circle(im, (350, 82), 31, (30, 60, 110), 3, L); cv2.circle(im, (350, 82), 27, (14, 22, 34), -1, L); cv2.rectangle(im, (446, 52), (458, 112), (20, 36, 62), -1)
        both(lambda a, k: cv2.fillPoly(a, [np.int32([(2, 44), (56, 52), (56, 112), (2, 120)])], k, L), (34, 66, 118))      # head
        for x in (14, 28, 42):
            for y in (43, 121): both(lambda a, k: cv2.circle(a, (x, y), 5, k, -1, L), (190, 200, 205))
        both(lambda a, k: cv2.rectangle(a, (56, 50), (322, 114), k, -1), (24, 42, 70)); cv2.rectangle(im, (56, 50), (60, 114), (225, 235, 240), -1)
        for i in range(1, 6): cv2.line(im, (60 + 50 * i, 50), (60 + 50 * i, 114), (150, 160, 165), 2)
        for x in (185, 285): cv2.circle(im, (x, 82), 4, (170, 180, 185), -1, L)
        _g["im"], _g["mask"] = im, cv2.GaussianBlur(mask, (3, 3), 0)[:, :, None].astype(np.float32) / 255
    return _g["im"], _g["mask"]


def small_guitar(im, s, t):
    a, m = _guitar(); p = im[GY:GY + 164, GX:GX + 508]; p[:] = (a * m + p * (1 - m)).astype(np.uint8)
    for i, f in enumerate(s.guitar):
        y = GY + 56 + i * 10.4; q = t - f["hit"]; amp = f["loud"] * 5 * math.exp(-q * 3) if q >= 0 else 0; x = np.linspace(GX + 58, GX + 452, 60); fret = f["fret"]
        x0 = GX + 60 + 50 * max(0, fret); k = np.clip((x - x0) / (GX + 452 - x0), 0, 1); yy = y + np.sin(k * np.pi) * np.sin(t * 60 + i) * amp
        c = (90, 90, 90) if fret < 0 else (120, 255, 160) if amp > .4 else (205, 215, 220)
        cv2.polylines(im, [np.stack([x, yy], 1).astype(np.int32)], False, c, 2 if i < 3 or amp > .4 else 1, cv2.LINE_AA)
        if fret > 0:
            cv2.circle(im, (int(GX + 60 + 50 * fret - 24), int(y)), 7, (120, 255, 160), -1, cv2.LINE_AA)
        elif fret < 0:
            for d in (-1, 1): cv2.line(im, (GX + 46, int(y) - 4 * d), (GX + 54, int(y) + 4 * d), (90, 90, 255), 2, cv2.LINE_AA)
    text(im, "OPEN" if s.chord == "OPEN" else s.chord, 300, 560, 150, (120, 255, 160), True); text(im, long_name(s.chord), 306, 660, 34, (210, 210, 210))


# ---- drawn hands for How It Works
BONES = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (0, 17, 18, 19, 20), (5, 9, 13, 17))


def pose(kind, z=1.0):
    p = np.zeros((21, 2)); p[0] = (0, 190); p[1] = (35, 165); p[2] = (58, 140); p[3] = (68, 105); p[4] = (75, 70)
    for f, (bx, up) in enumerate(((-22, 1.0), (0, 1.08), (20, 1.0), (40, .82))):
        b = 5 + 4 * f; p[b] = (bx, 90)
        for j, h in ((1, 45), (2, 70), (3, 92)): p[b + j] = (bx * (1.05 + .1 * j), 90 - h * up)
    q = p.copy()
    def curl(f): b = 5 + 4 * f; q[b + 1:b + 4] = ((p[b][0], 62), (p[b][0] + 4, 92), (p[b][0] + 4, 118))
    if kind == "point": [curl(f) for f in (1, 2, 3)]; q[3], q[4] = (40, 116), (18, 108); o = q[8]
    elif kind == "pinch": q[8], q[7], q[4], o = (-2, 34), (-24, 42), (8, 42), np.array((3, 38))
    elif kind == "three": q[8], q[7], q[12], q[11], q[4], o = (-4, 32), (-26, 36), (12, 28), (6, 16), (6, 44), np.array((5, 35))
    else: o = q[9]
    return p * (1 - z) + q * z - o


def hand(im, x, y, kind, z=1.0, size=.52, flip=False, c=(235, 235, 235)):
    p = pose(kind, z) * size * (-1 if flip else 1, 1) + (x, y); i = p.astype(np.int32)
    for w, k in ((11, (70, 70, 70)), (6, c)):
        for b in BONES: cv2.polylines(im, [i[list(b)]], False, k, w, cv2.LINE_AA)


def string(im, x0, x1, y, c, amp=0, t=0):
    x = np.linspace(x0, x1, 40); cv2.polylines(im, [np.stack([x, y + np.sin((x - x0) / max(1, x1 - x0) * np.pi) * np.sin(t * 50) * amp], 1).astype(np.int32)], False, c, 4, cv2.LINE_AA)


G_, B_, Y_ = (120, 255, 160), (255, 170, 70), (60, 220, 255)


def _make(im, x, y, q):
    d = 22 + 78 * min(1, q * 1.7); z = 1 if q < .72 else 0; string(im, x - d, x + d, y, G_); hand(im, x - d, y, "pinch", z); hand(im, x + d, y, "pinch", z, flip=True)


def _change(im, x, y, q):
    d = 45 + 50 * (.5 - .5 * math.cos(q * 6.28)); string(im, x - d - 16, x + d + 16, y, Y_); hand(im, x - d, y, "pinch"); hand(im, x + d, y, "pinch", flip=True); text(im, "GAB"[min(2, int((d - 45) / 17))] + "4", x - 13, y - 48, 34, Y_, True)


def _throw(im, x, y, q):
    k = min(1, max(0, (q - .25) / .4)); a, b = x - 45 + 118 * k, y + 28 - 50 * k; c = (90, 90, 255)
    cv2.rectangle(im, (x + 62, y - 36), (x + 94, y), c, 3); cv2.line(im, (x + 55, y - 43), (x + 101, y - 43), c, 3)
    if q < .85: string(im, a - 42, a + 42, b, B_)
    hand(im, a, b, "three", 1 if q < .72 else 0, .46)


def _wipe(im, x, y, q):
    k = min(1, max(0, (q - .3) / .5)); a = x - 80 + 160 * k
    if a < x + 20: string(im, x - 40, x + 80, y - 10, B_)
    if a < x + 40: string(im, x - 20, x + 90, y + 24, G_)
    hand(im, a, y + 6, "palm", 1, .46); cv2.ellipse(im, (int(a), int(y + 6)), (34, 34), -90, 0, int(360 * min(1, q / .3)), (90, 90, 255) if k else G_, 3, cv2.LINE_AA)


def _play(im, x, y, q):
    b = y + 42 * math.cos(q * 6.28)
    for i, c in enumerate((B_, Y_, G_)): string(im, x - 90, x + 90, y - 26 + 26 * i, c, 5 * max(0, 1 - abs(b - (y - 26 + 26 * i)) / 30), q * 9)
    hand(im, x, b, "point", 1, .46)


def _rest(im, x, y, q):
    b = (int(x - 70), int(y - 34), int(x + 70), int(y + 8)); frame(im, b, Y_, q * 1.3, .5); middle(im, "SETTINGS", b, 26); hand(im, x, y - 6, "point", 1, .46)


def _chord(im, x, y, q):
    n = int(q * 3) % 3
    for i, w in enumerate(("C", "Am", "G")):
        b = (int(x - 95 + 66 * i), int(y - 34), int(x - 39 + 66 * i), int(y + 10)); frame(im, b, G_ if i == n else (170, 170, 170), 0, .5, 3 if i == n else 1); middle(im, w, b, 32, G_ if i == n else (200, 200, 200))
    hand(im, x - 60 + 66 * n, y + 2, "point", 1, .44)


CARDS = {False: ((_make, "Make a string", ("Join thumb and finger of BOTH hands,", "pull them apart to the note you want,", "then open your fingers.")), (_change, "Change its note", ("Hold the string with both hands,", "one on each side. Longer = higher,", "shorter = lower.")),
                 (_throw, "Delete one string", ("ONE hand: join thumb, index and middle", "finger on the string. Throw it into the", "dustbin and open your fingers.")), (_wipe, "Clear an area", ("Hold your open palm still until the", "circle turns red. Then move it over", "the strings.")),
                 (_play, "Play", ("Move one finger up and down across", "the strings. Fast = loud.", "")), (_rest, "Press a button", ("Rest one finger on it until it is full.", "GUITAR = a real guitar.", "SETTINGS = other instruments."))),
         True: ((_chord, "Choose a chord", ("Touch a chord on the left side with", "one hand: C, G, Em, Am ...", "It stays until you touch another.")), (_play, "Strum", ("Move your other hand up and down", "across the six strings.", "Fast = loud.")),
                (_rest, "Press a button", ("Rest one finger on it until it is full.", "SETTINGS = other instruments.", "MY STRINGS = your own strings.")), (None, "Try this song", ("G  -  D  -  Em  -  C", "Strum each chord four times,", "then start again.")),
                (None, "The small guitar", ("Green dots: where the fingers go.", "Red cross: this string is not played.", "Green string: you hit it now.")), (None, "With your voice", ("\"Hey Jarvis, E minor chord\"", "\"Hey Jarvis, change to piano\"", "\"Hey Jarvis, stop music mode\"")))}


def how(im, s, t):
    im[:] = cv2.convertScaleAbs(im, alpha=.16); text(im, "How the guitar works" if s.real else "How it works", 40, 20, 62, (255, 255, 255), True)
    for i, (f, head, rows) in enumerate(CARDS[s.real]):
        x, y = 30 + 615 * (i % 2), 92 + 206 * (i // 2); cv2.rectangle(im, (x, y), (x + 600, y + 196), (95, 95, 95), 1, cv2.LINE_AA); q = (t * .42 + i * .13) % 1; w = 232 if f else 24
        if f:
            box = im[y + 1:y + 195, x + 1:x + 232]; f(box, 116, 84, q)
        text(im, head, x + w, y + 24, 42, Y_, True)
        for j, r in enumerate(rows): text(im, r, x + w, y + 80 + 32 * j, 30, (225, 225, 225))
    frame(im, HOW["close"], (90, 90, 255), wait(s, "close", t)); middle(im, "CLOSE", HOW["close"], 38)


def settings(im, s, t, sound):
    im[:] = cv2.convertScaleAbs(im, alpha=.2); text(im, "Settings", 90, 26, 62, (255, 255, 255), True); text(im, "Rest your finger on an instrument", 90, 94, 34, (200, 200, 200))
    for n, b in SET.items():
        on = n == sound; c = G_ if on else (90, 90, 255) if n == "close" else (190, 190, 190); frame(im, b, c, wait(s, n, t), .5, 4 if on else 2)
        middle(im, {"pitch up": "+", "pitch down": "-", "close": "CLOSE"}.get(n, n.title()), b, 70 if n.startswith("pitch") else 38, (255, 255, 255) if n != "close" else c)
    middle(im, f"PITCH {s.shift:+d}" if s.shift else "PITCH 0", (260, 570, 480, 660), 42, Y_)
