"""
BAR_V112: what you see after "Hey Jarvis" (version 1.12).

  the pet opens a circle of orange light and jumps in -> three lines of light fly to the top of the screen
  -> the small black bar opens there. While JARVIS explains something the bar grows into a card.
  "Go" plays it backwards and the pet comes out again.

It is one see-through window drawn with real transparency (no box). Clicks go through it to the window below,
so it never blocks a browser tab, and it can never switch a mode. JARVIS tells it what to show (jarvis_bar_link).
"""
import ctypes, ctypes.wintypes as wt, math, os, random, re, sys, time, traceback
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import jarvis_bar_link as L

VERSION = "1.13"
u32, g32, k32 = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("gdi32"), ctypes.WinDLL("kernel32", use_last_error=True)
CYAN, CYAN2 = (255, 59, 59), (255, 96, 90)          # PILL_V1: red for the owner


def tint(guest):
    """PILL_V1: red = the owner, blue = guest mode. True when the colour changed"""
    global CYAN, CYAN2
    new = ((30, 144, 255), (96, 176, 255)) if guest else ((255, 59, 59), (255, 96, 90))
    if new[0] == CYAN:
        return False
    CYAN, CYAN2 = new
    return True


FONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"


def log(text):
    try:
        with open(BASE / "error.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%dT%H:%M:%S") + " BAR: " + str(text)[:1500] + "\n")
    except OSError:
        pass


# ------------------------------------------------------------ text
_fonts = {}


def font(kind, px):
    """kind: head (bold), body, mono"""
    key = (kind, int(px))
    if key not in _fonts:
        for name, _ in {"head": (("segoeuib.ttf", None), ("arialbd.ttf", None)),
                           "body": (("segoeui.ttf", None), ("arial.ttf", None)),
                           "mono": (("CascadiaMono.ttf", None), ("consola.ttf", None))}[kind]:
            try:
                f = ImageFont.truetype(str(FONTS / name), int(px))
                break
            except Exception:
                f = None
        _fonts[key] = f or ImageFont.load_default(int(px))
    return _fonts[key]


INDIC = re.compile(r"[\u0900-\u0DFF]")


class _Gdi:
    """Kannada and Hindi letters join together; Windows itself draws them right."""

    def __init__(self):
        self.dc = g32.CreateCompatibleDC(None)
        self.f = {}

    def use(self, px, bold):
        k = (int(px), bold)
        if k not in self.f:
            self.f[k] = g32.CreateFontW(-int(px), 0, 0, 0, 600 if bold else 400, 0, 0, 0, 1, 0, 0, 4, 0, "Nirmala UI")
        g32.SelectObject(self.dc, self.f[k])

    def width(self, text, px, bold):
        self.use(px, bold)
        s = wt.SIZE()
        g32.GetTextExtentPoint32W(self.dc, text, len(text.encode("utf-16-le")) // 2, ctypes.byref(s))
        return s.cx

    def mask(self, text, px, bold):
        w, h = max(1, self.width(text, px, bold)) + 4, int(px * 1.7)
        bits, bi = ctypes.c_void_p(), BITMAPINFO(w, -h)
        bmp = g32.CreateDIBSection(self.dc, ctypes.byref(bi), 0, ctypes.byref(bits), None, 0)
        old = g32.SelectObject(self.dc, bmp)
        g32.SetBkMode(self.dc, 1); g32.SetTextColor(self.dc, 0xFFFFFF)
        g32.TextOutW(self.dc, 1, 0, text, len(text.encode("utf-16-le")) // 2)
        g32.GdiFlush()
        a = np.frombuffer((ctypes.c_ubyte * (w * h * 4)).from_address(bits.value), np.uint8).reshape(h, w, 4)[:, :, 1].copy()
        g32.SelectObject(self.dc, old); g32.DeleteObject(bmp)
        return Image.fromarray(a, "L")


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("size", wt.DWORD), ("w", wt.LONG), ("h", wt.LONG), ("planes", wt.WORD), ("bits", wt.WORD), ("comp", wt.DWORD),
                ("img", wt.DWORD), ("x", wt.LONG), ("y", wt.LONG), ("used", wt.DWORD), ("imp", wt.DWORD), ("col", wt.DWORD * 3)]

    def __init__(self, w, h):
        super().__init__(40, w, h, 1, 32, 0)


H = ctypes.c_void_p
g32.CreateCompatibleDC.restype = g32.CreateFontW.restype = g32.CreateDIBSection.restype = g32.SelectObject.restype = H
g32.CreateCompatibleDC.argtypes = [H]; g32.SelectObject.argtypes = [H, H]; g32.DeleteObject.argtypes = [H]
g32.CreateDIBSection.argtypes = [H, H, wt.UINT, H, H, wt.DWORD]
g32.GetTextExtentPoint32W.argtypes = [H, wt.LPCWSTR, ctypes.c_int, H]
g32.TextOutW.argtypes = [H, ctypes.c_int, ctypes.c_int, wt.LPCWSTR, ctypes.c_int]
g32.SetBkMode.argtypes = [H, ctypes.c_int]; g32.SetTextColor.argtypes = [H, wt.DWORD]
_gdi = []


def gdi():
    if not _gdi:
        _gdi.append(_Gdi())
    return _gdi[0]


def width(text, kind, px):
    return gdi().width(text, px, kind == "head") if INDIC.search(text) else font(kind, px).getlength(text)


def put(d, xy, text, kind, px, color):
    if INDIC.search(text):
        d.bitmap((int(xy[0]), int(xy[1] - px * 0.22)), gdi().mask(text, px, kind == "head"), fill=color)
    else:
        d.text(xy, text, font=font(kind, px), fill=color)


def wrap(text, kind, px, room, most):
    lines, cur = [], ""
    for w in str(text).split():
        t = (cur + " " + w).strip()
        if width(t, kind, px) <= room or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    if len(lines) > most:
        lines = lines[:most]
        lines[-1] = clip(lines[-1] + " …", kind, px, room, True)
    return [clip(x, kind, px, room) for x in lines]


def clip(text, kind, px, room, cut=False):
    if width(text, kind, px) <= room:
        return text
    base = text.rstrip(" …")
    while base and width(base + "…", kind, px) > room:
        base = base[:-1]
    return base.rstrip() + "…"


# ------------------------------------------------------------ light (drawn on black, added on top)
def light(img, blur):
    """thin bright lines -> the same lines with a soft glow around them"""
    h, w = img.shape[:2]
    near = cv2.GaussianBlur(img, (0, 0), max(0.6, blur * 0.35))
    q = 4 if blur > 5 else 2                                                    # the wide glow is drawn small: much faster
    far = cv2.GaussianBlur(cv2.resize(img, (max(1, w // q), max(1, h // q)), interpolation=cv2.INTER_AREA), (0, 0), max(0.6, blur / q))
    return cv2.add(cv2.add(img, near), cv2.resize(far, (w, h), interpolation=cv2.INTER_LINEAR))


def pts(xy):
    return np.round(np.asarray(xy, np.float32) * 16).astype(np.int32).reshape(-1, 1, 2)


def line(img, xy, rgb, th=1):
    cv2.polylines(img, [pts(xy)], False, rgb[::-1], max(1, int(round(th))), cv2.LINE_AA, 4)


def dim(rgb, k):
    return tuple(int(max(0, min(255, c * k))) for c in rgb)


def to_layer(bgr, k=1.0):
    """light on black -> premultiplied BGRA: black is completely see-through"""
    if k < 1:
        bgr = cv2.convertScaleAbs(bgr, alpha=max(0.0, k))
    b, g, r = cv2.split(bgr)
    return cv2.merge((b, g, r, cv2.max(cv2.max(b, g), r)))


class Portal:
    """Doctor Strange's circle: many thin orange threads running round, with sparks flying off."""

    def __init__(self, r, seed=7):
        rnd = random.Random(seed)
        self.r, self.size = r, int(r * 3.3) & ~1
        self.th = []
        for i in range(120):
            wild = rnd.random() < 0.28
            self.th.append((rnd.uniform(0, 6.283), rnd.uniform(0.6, 2.6) if not wild else rnd.uniform(0.5, 1.2),
                            1 + rnd.gauss(0, 0.035 if not wild else 0.10), rnd.uniform(0, 0.05 if not wild else 0.16), rnd.uniform(0, 6.283),
                            rnd.uniform(5, 11) * (1 if rnd.random() < 0.85 else 0.6), rnd.uniform(0.35, 1.0) * (0.55 if wild else 1),
                            rnd.choice(((255, 140, 26), (255, 176, 52), (255, 112, 16), (255, 205, 110)))))
        self.v = np.array([x[:6] for x in self.th])
        self.u = np.linspace(0, 1, 22)[None, :]
        g = {}
        for i, x in enumerate(self.th):
            g.setdefault((x[7], round(x[6] * 4) / 4 or 0.2), []).append(i)
        self.groups = list(g.items())
        self.w = np.array([(rnd.uniform(0, 6.283), rnd.uniform(0.5, 1.6), rnd.uniform(0, 1), rnd.uniform(0.05, 0.16)) for _ in range(70)])

    def frame(self, t, grow, fade=1.0, dark=1.0):
        """grow 0..1: the size of the circle"""
        n = self.size
        img = np.zeros((n, n, 3), np.uint8)
        c, r = n / 2, self.r * grow
        if r > 2:
            v = self.v
            a = v[:, :1] + t * v[:, 5:6] + self.u * v[:, 1:2] * min(1, 0.25 + grow)
            rr = r * v[:, 2:3] * (1 + v[:, 3:4] * np.cos(2 * (a - v[:, 4:5])))
            xy = np.round(np.stack([c + rr * np.cos(a), c + rr * np.sin(a)], 2) * 16).astype(np.int32)
            for (col, br), who in self.groups:
                for i, k in ((0, 0.35), (8, 0.7), (15, 1.0)):                  # the head of a thread is brighter than its tail
                    cv2.polylines(img, list(xy[who, i:i + 9]), False, dim(col, br * k)[::-1], 1, cv2.LINE_AA, 4)
            w = self.w
            q = (w[:, 2] + t * w[:, 1]) % 1
            a0, a1 = w[:, 0] + t * 5, w[:, 0] + t * 5 + w[:, 3]
            r0, r1 = r * (1 + q * 0.45), r * (1 + q * 0.5)
            xy = np.round(np.stack([np.stack([c + r0 * np.cos(a0), c + r0 * np.sin(a0)], 1), np.stack([c + r1 * np.cos(a1), c + r1 * np.sin(a1)], 1)], 1) * 16).astype(np.int32)
            for k in range(4):
                some = np.flatnonzero((q * 4).astype(int) == k)
                if len(some):
                    cv2.polylines(img, list(xy[some]), False, dim((255, 190, 90), 1 - k / 4)[::-1], 1, cv2.LINE_AA, 4)
        out = to_layer(light(img, self.r * 0.06), fade)
        if dark > 0 and r > 6:                                                 # inside: the dark other side
            m = np.zeros((n, n), np.uint8)
            cv2.circle(m, (int(c), int(c)), int(r * 0.97), int(244 * dark * fade), -1, cv2.LINE_AA)
            out[:, :, 3] = cv2.max(cv2.extractChannel(out, 3), cv2.blur(m, (int(self.r * 0.1) | 1,) * 2))
        return out


def path(a, b, k, bend):
    """a curved way from the circle to the top of the screen"""
    k = np.asarray(k)[:, None]
    a, b = np.array(a, float), np.array(b, float)
    m1, m2 = np.array([a[0] + bend, a[1] * 0.45 + b[1] * 0.55]), np.array([b[0] + bend * 0.6, b[1] + (a[1] - b[1]) * 0.10])
    return (1 - k) ** 3 * a + 3 * (1 - k) ** 2 * k * m1 + 3 * (1 - k) * k ** 2 * m2 + k ** 3 * b


def comet(a, b, p, back, gap, thick):
    """three lines of light on their way: p 0..1. Returns (picture, x, y)"""
    k = np.clip(np.linspace(p - 0.30, p, 26), 0, 1)
    side = (a[0] - b[0]) * 0.18
    ways = [path((a[0] + i * gap, a[1]), (b[0] + i * gap, b[1]), k, side + i * gap * 5 * math.sin(math.pi * min(1, max(0, p)))) for i in (-1, 0, 1)]
    al = np.concatenate(ways)
    pad = int(thick * 14)
    x0, y0 = np.floor(al.min(0)).astype(int) - pad
    x1, y1 = np.ceil(al.max(0)).astype(int) + pad
    img = np.zeros((y1 - y0, x1 - x0, 3), np.uint8)
    heat = max(0, min(1, p if not back else 1 - p))
    col = [int(o + (c - o) * L.ease(heat * 1.5 - 0.2)) for o, c in zip((255, 160, 50), CYAN)]
    for w in ways:
        for i in range(25):
            line(img, w[i:i + 2] - (x0, y0), dim(col, ((i + 1) / 25) ** 2), thick * (0.6 + 0.8 * i / 25))
        cv2.circle(img, tuple(np.round((w[-1] - (x0, y0)) * 16).astype(int).tolist()), int(thick * 22), (255, 255, 235), -1, cv2.LINE_AA, 4)
    return to_layer(light(img, thick * 4)), int(x0), int(y0)


# ------------------------------------------------------------ the bar and the card
def tag(card):
    """the same card again? (its words, not its place in memory)"""
    return repr((card.get("id"), card.get("kind"), card.get("title"), card.get("steps")))


class Face:
    """Draws the bar and the card. s = Windows scaling (1.5 on this laptop)."""

    name = "JARVIS"

    def __init__(self, s, screen_w):
        self.s = s
        self.w = int(min(420 * s, screen_w * 0.5)) & ~1                          # the open card
        self.h = int(32 * s)
        self.small = int(140 * s) & ~1                                          # PILL_V1: the pill
        self.pad = int(10 * s)
        self.cache = {}

    def keep(self, key, make):
        if key not in self.cache:
            if len(self.cache) > 24:
                self.cache.pop(next(iter(self.cache)))
            self.cache[key] = make()
        return self.cache[key]

    def panel(self, w, h, head):
        return self.keep(("glass", w, h, head), lambda: self.glass(w, h, head))

    def glass(self, w, h, head):
        """the black glass, drawn double size and made smaller: smooth corners. RGBA, not multiplied yet."""
        p, s = self.pad, self.s
        W, HH = w + 2 * p, h + 2 * p
        im = Image.new("RGBA", (W * 2, HH * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r = int(min(self.h / 2, w / 2, h / 2) * 2)
        for i in range(p, 0, -1):                                                # a soft shadow
            d.rounded_rectangle((2 * p - i * 2, 2 * p - i * 2, 2 * (p + w) + i * 2, 2 * (p + h) + i * 2), r + i * 2, fill=(0, 6, 10, int(70 * (1 - i / p) ** 2)))
        d.rounded_rectangle((2 * p, 2 * p, 2 * (p + w) - 1, 2 * (p + h) - 1), r, fill=(8, 9, 12, 255), outline=(24, 26, 31, 255), width=max(2, int(s * 1.6)))
        return im.resize((W, HH), Image.LANCZOS)

    @staticmethod
    def done(im):
        a = np.asarray(im).astype(np.uint16)
        al = a[:, :, 3:4]
        return np.dstack([(a[:, :, 2::-1] * al // 255).astype(np.uint8), al[:, :, 0].astype(np.uint8)])

    def bars(self, f, t, mode, mic, k=1.0, x=None):
        """the three lines: they move with your voice, wait, think and speak"""
        s, p = self.s, self.pad
        n = self.h
        img = np.zeros((n, n, 3), np.uint8)
        cx, cy = n * 0.52, n / 2
        for i in (-1, 0, 1):
            if mode == "listen":
                v = 0.42 + min(1, mic * 2.2) * (0.5 + 0.5 * math.sin(t * 17 + i * 2.1))
            elif mode == "speak":
                v = 0.55 + 0.45 * math.sin(t * 11 + i * 1.7) * math.sin(t * 3.1 + i)
            elif mode == "think":
                v = 0.40 + 0.5 * max(0, math.sin(t * 6 - i * 1.1))
            else:
                v = 0.62
            hh = n * 0.24 * max(0.18, min(1.0, v))
            line(img, [(cx + i * 6 * s, cy - hh), (cx + i * 6 * s, cy + hh)], dim(CYAN, k), 2.3 * s)
        g = cv2.add(img, cv2.convertScaleAbs(cv2.GaussianBlur(img, (0, 0), 2.6 * s), alpha=0.8))
        x = int(p + 3 * s) if x is None else int(x - n / 2)
        x = max(0, min(f.shape[1] - n, x))
        f[p:p + n, x:x + n, :3] = cv2.add(f[p:p + n, x:x + n, :3], g)

    def words(self, st):
        return " ".join(str(st.get("line") or "").split())

    def want(self, st):
        """PILL_V1: how wide the pill wants to be: small, and only as wide as the words need"""
        text = self.words(st)
        if not text:
            return self.small
        return self.keep(("want", text), lambda: int(max(self.small, min(self.w, width(text, "body", 13 * self.s) + self.h * 1.9))) & ~1)

    def bar(self, t, st, open_k=1.0, wide=None):
        goal = self.want(st)
        full = goal if wide is None else wide
        w = max(self.h, int(full * open_k)) & ~1
        f = self.done(self.glass(w, self.h, False)) if w not in (self.small, goal) else self.keep(("bar", w), lambda: self.done(self.glass(w, self.h, False))).copy()
        self.bars(f, t, st.get("mode", "idle"), st.get("mic", 0), x=self.pad + self.h / 2 if open_k < 0.35 else None)
        text = self.words(st)
        if text and open_k >= 1 and w == goal:
            me = bool(st.get("mine"))
            self.lay(f, self.keep(("line", text, me), lambda: self.text_line(text, me, w)), 1.0)
        return f

    def text_line(self, text, mine, w):
        s, p = self.s, self.pad
        im = Image.new("RGBA", (w + 2 * p, self.h + 2 * p), (0, 0, 0, 0))
        px = 13 * s
        put(ImageDraw.Draw(im), (p + self.h * 1.25, p + self.h / 2 - px * 0.64), clip(text, "body", px, w - self.h * 1.8), "body", px, (150, 163, 172, 255) if mine else (240, 243, 245, 255))
        return self.done(im)

    @staticmethod
    def lay(f, top, k):
        """top over f, both premultiplied"""
        if k < 1:
            top = cv2.convertScaleAbs(top, alpha=k)
        a = cv2.bitwise_not(cv2.extractChannel(top, 3))
        f[:] = cv2.add(cv2.multiply(f, cv2.merge((a, a, a, a)), scale=1 / 255.0), top)

    # ---- the card
    def plan(self, card):
        """where every line of text goes, over the whole width; the height follows the text (NAMES_PATCH: no drawing beside it)"""
        s = self.s
        left = 20 * s
        room = self.w - left - 18 * s
        y = self.h + 6 * s
        out = []
        kind, title = str(card.get("kind") or "EXPLANATION").upper(), str(card.get("title") or "").upper()
        if width(f"{kind}: {title}", "head", 13.5 * s) <= room:
            out.append(("head", left, y, [(f"{kind}: ", (240, 247, 250)), (title, CYAN)], -1)); y += 26 * s
        else:
            out.append(("mono", left, y, [(kind, (120, 140, 150))], -1)); y += 17 * s
            for ln in wrap(title, "head", 13.5 * s, room, 2):
                out.append(("head", left, y, [(ln, CYAN)], -1)); y += 21 * s
            y += 8 * s
        for i, (name, body) in enumerate(card.get("steps") or []):
            if name:
                tag = f"STEP {i + 1:02d}: "
                nm = clip(str(name).upper() + (" —" if body else ""), "head", 12.5 * s, room - 14 * s - width(tag, "head", 12.5 * s))
                out.append(("step", left + 14 * s, y, [(tag, CYAN), (nm, (240, 247, 250))], i)); y += 17 * s
            for j, ln in enumerate(wrap(body, "body", 12.5 * s, room - 14 * s, 2 if name else 3)):
                out.append(("text" if name or j else "dot", left + 14 * s, y, [(ln, (222, 230, 235))], i)); y += 17 * s
            y += 6 * s
        return out, int(y + 22 * s)

    def card_text(self, card, shown, h, foot):
        s, p = self.s, self.pad
        im = Image.new("RGBA", (self.w + 2 * p, h + 2 * p), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        t = "ONLINE"
        x = p + self.w - 18 * s - width(t, "mono", 9 * s)
        put(d, (x, p + self.h / 2 - 6 * s), t, "mono", 9 * s, CYAN + (255,))
        d.ellipse((x - 14 * s, p + self.h / 2 - 3.5 * s, x - 7 * s, p + self.h / 2 + 3.5 * s), fill=CYAN + (255,))
        rows, _ = self.keep(("plan", tag(card)), lambda: self.plan(card))
        for kind, x, y, parts, i in rows:
            if i > shown:
                continue
            fk, px = {"head": ("head", 13.5), "mono": ("mono", 9.5), "step": ("head", 12.5)}.get(kind, ("body", 12.5))
            if kind in ("step", "dot"):
                d.ellipse((p + x - 11 * s, p + y + 5 * s, p + x - 6.5 * s, p + y + 9.5 * s), fill=CYAN + (255,))
            xx = p + x
            for text, col in parts:
                put(d, (xx, p + y), text, fk, px * s, col + (255,)); xx += width(text, fk, px * s)
        put(d, (p + 20 * s, p + h - 20 * s), foot, "mono", 8.5 * s, (112, 128, 138, 255))
        return self.done(im)

    def card(self, t, st, card, k, shown, active, wide=None):
        """k 0..1: how far the card is open"""
        full = self.keep(("plan", tag(card)), lambda: self.plan(card))[1]
        s, p = self.s, self.pad
        h = int(self.h + (full - self.h) * k)
        w = (int((wide or self.small) + (self.w - (wide or self.small)) * k) if k < 1 else self.w) & ~1
        glass = lambda: self.done(self.glass(w, h, False))
        fade = max(0.0, k * 2.2 - 1.2)
        n = len(card.get("steps") or [])
        self.name = str(st.get("name") or "JARVIS").upper()
        foot = f"{self.name} v{VERSION} // " + (f"STEP {max(0, active) + 1} OF {n} // " if n > 1 else "") + ("SPEAKING" if st.get("speaking") else "READY")
        text = lambda: self.keep(("text", tag(card), shown, foot), lambda: self.card_text(card, shown, full, foot))
        if k >= 1:                                                              # open: glass and words are one ready picture
            def both():
                f = glass(); self.lay(f, text(), 1.0); return f
            f = self.keep(("open", tag(card), shown, foot), both).copy()
        else:
            f = glass()
            if fade > 0:
                x = (self.w - w) // 2
                self.lay(f, text()[:f.shape[0], x:x + f.shape[1]], fade)
        self.bars(f, t, st.get("mode", "idle"), st.get("mic", 0))
        return f


# ------------------------------------------------------------ the see-through window
class POINT(ctypes.Structure):
    _fields_ = [("x", wt.LONG), ("y", wt.LONG)]


class BLEND(ctypes.Structure):
    _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("alpha", ctypes.c_ubyte), ("fmt", ctypes.c_ubyte)]


WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, H, wt.UINT, ctypes.c_size_t, ctypes.c_ssize_t)


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", wt.UINT), ("proc", WNDPROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("inst", H), ("icon", H), ("cur", H), ("bg", H), ("menu", wt.LPCWSTR), ("name", wt.LPCWSTR)]


u32.DefWindowProcW.restype = ctypes.c_ssize_t
u32.DefWindowProcW.argtypes = [H, wt.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
u32.CreateWindowExW.restype = H
u32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD] + [ctypes.c_int] * 4 + [H] * 4
u32.UpdateLayeredWindow.argtypes = [H, H, H, H, H, H, wt.DWORD, H, wt.DWORD]
u32.SetWindowPos.argtypes = [H, H] + [ctypes.c_int] * 4 + [wt.UINT]
u32.ShowWindow.argtypes = [H, ctypes.c_int]; u32.IsWindow.argtypes = [H]
u32.SetWindowDisplayAffinity.argtypes = [H, wt.DWORD]
k32.GetModuleHandleW.restype = H; k32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
u32.DispatchMessageW.argtypes = [H]; u32.PeekMessageW.argtypes = [H, H, wt.UINT, wt.UINT, wt.UINT]
_proc = WNDPROC(lambda h, m, w, l: -1 if m == 0x84 else u32.DefWindowProcW(h, m, w, l))
_cls = []


class Layer:
    def __init__(self, title):
        if not _cls:
            c = WNDCLASS(proc=_proc, inst=k32.GetModuleHandleW(None), name="JarvisBarWindow")
            u32.RegisterClassW(ctypes.byref(c)); _cls.append(c)
        # layered, click-through, always on top, not in the taskbar, never takes the keyboard
        self.h = u32.CreateWindowExW(0x80000 | 0x20 | 0x8 | 0x80 | 0x8000000, "JarvisBarWindow", title, 0x80000000, 0, 0, 8, 8, None, None, k32.GetModuleHandleW(None), None)
        self.dc, self.size, self.bmp, self.on, self.hid = g32.CreateCompatibleDC(None), None, None, False, False

    def show(self, img, x, y, under=None):
        h, w = img.shape[:2]
        if self.size != (w, h):
            bits, bi = ctypes.c_void_p(), BITMAPINFO(w, -h)
            new = g32.CreateDIBSection(self.dc, ctypes.byref(bi), 0, ctypes.byref(bits), None, 0)
            g32.SelectObject(self.dc, new)
            if self.bmp:
                g32.DeleteObject(self.bmp)
            self.bmp, self.size = new, (w, h)
            self.mem = np.frombuffer((ctypes.c_ubyte * (w * h * 4)).from_address(bits.value), np.uint8).reshape(h, w, 4)
        np.copyto(self.mem, img)
        g32.GdiFlush()
        sz, zero, at, bl = wt.SIZE(w, h), POINT(0, 0), POINT(int(x), int(y)), BLEND(0, 0, 255, 1)
        ok = u32.UpdateLayeredWindow(self.h, None, ctypes.byref(at), ctypes.byref(sz), self.dc, ctypes.byref(zero), 0, ctypes.byref(bl), 2)
        if not self.on:
            u32.ShowWindow(self.h, 4)
            u32.SetWindowPos(self.h, H(under or -1), 0, 0, 0, 0, 0x13)
            self.on = True
        return bool(ok)

    def top(self):
        u32.SetWindowPos(self.h, H(-1), 0, 0, 0, 0, 0x13)

    def hide(self):
        if self.on:
            u32.ShowWindow(self.h, 0); self.on = False

    def secret(self, on):
        """while JARVIS itself works on the screen, its pictures of the screen do not show the bar"""
        if on != self.hid:
            u32.SetWindowDisplayAffinity(self.h, 0x11 if on else 0); self.hid = on


def pump():
    m = wt.MSG()
    while u32.PeekMessageW(ctypes.byref(m), None, 0, 0, 1):
        u32.DispatchMessageW(ctypes.byref(m))


# ------------------------------------------------------------ the show
class Show:
    def __init__(self, test=False):
        self.s = u32.GetDpiForSystem() / 96
        self.sw, self.sh = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)
        self.face = Face(self.s, self.sw)
        self.ring = Portal(92 * self.s)
        self.link, self.pet = L.state(test), L.pet(test)
        self.a, self.b = Layer("JARVIS bar"), Layer("JARVIS circle")
        self.spot, self.k, self.ck, self.card, self.topped = None, 0.0, 0.0, None, 0
        self.last = time.time()
        self.y = int(6 * self.s)
        self.wide, self.was = float(self.face.small), None

    def pet_spot(self):
        p = self.pet.get()
        if p and abs(time.time() - p.get("t", 0)) < 3:
            return p["x"] + p["w"] / 2, p["y"] + p["h"] / 2, p.get("hwnd")
        return self.sw - 110 * self.s, self.sh - 150 * self.s, None

    def place(self, f):
        self.a.show(f, (self.sw - f.shape[1]) // 2, self.y - self.face.pad)
        if time.time() - self.topped > 2:
            self.topped = time.time(); self.a.top()

    def step(self):
        """one picture. Returns how long to wait for the next one"""
        now = time.time()
        dt, self.last = min(0.1, now - self.last), now
        st = self.link.get()
        if not L.fresh(st) or st.get("dash") or st.get("away"):
            self.a.hide(); self.b.hide(); self.k = self.ck = 0.0; self.spot = None
            return 0.1
        if tint(bool(st.get("guest"))):
            self.face.cache.clear(); self.was = None
        self.a.secret(bool(st.get("work"))); self.b.secret(bool(st.get("work")))
        goal = (self.sw / 2, self.y + self.face.h / 2)
        moving = False
        if st.get("open"):
            e = now - st.get("open_t", 0)
            if st.get("portal") and e < L.OPEN_B + 0.1:
                moving = True
                if self.spot is None:
                    self.spot = self.pet_spot()
                self.circle(e, L.RING_IN, L.RING_OUT, 0.0)
                if L.FLY_A <= e < L.FLY_B:
                    self.fly(L.ease((e - L.FLY_A) / (L.FLY_B - L.FLY_A)), goal, False)
                elif e >= L.FLY_B:
                    self.k = L.ease((e - L.FLY_B) / (L.OPEN_B - L.FLY_B))
            else:
                self.k = min(1.0, self.k + dt / 0.28)
        else:
            e = now - st.get("shut_t", 0)
            if st.get("portal") and e < L.RING2_B + 0.05 and self.spot is not None:
                moving = True
                self.ck = 0.0
                self.circle(e - L.RING2_A, 0.3, L.RING2_B - L.RING2_A, 0.0)
                if e < L.SHUT_B:
                    self.k = 1 - L.ease(e / L.SHUT_B)
                    if self.k < 0.02: self.a.hide()
                elif e < L.BACK_B:
                    self.k = 0.0
                    self.fly(1 - L.ease((e - L.SHUT_B) / (L.BACK_B - L.SHUT_B)), goal, True)
                else:
                    self.k = 0.0; self.a.hide()
            else:                                                   # JARVIS tells something by itself: the bar just drops in
                self.spot = None
                want = bool(st.get("speaking")) or bool(st.get("card")) or now < st.get("stay", 0)
                self.k = min(1.0, self.k + dt / 0.28) if want else max(0.0, self.k - dt / 0.25)
        if not moving:
            self.b.hide()
        flying = moving and self.k <= 0
        if self.k <= 0:
            if not flying:
                self.a.hide()
                return 0.1 if not moving else 0.016
            return 0.012
        # the card
        c = st.get("card")
        if c and self.k >= 1:
            self.card = c
            self.ck = min(1.0, self.ck + dt / 0.38)
        else:
            self.ck = max(0.0, self.ck - dt / 0.30)
        goal_w = self.face.want(st)
        if self.ck <= 0 and self.wide != goal_w:                                # PILL_V1: it glides to its new width
            gap = goal_w - self.wide
            self.wide = float(goal_w) if abs(gap) < 3 else self.wide + gap * min(1.0, dt * 14)
        gliding = self.wide != goal_w and self.ck <= 0
        still = (st.get("line"), st.get("mine"), CYAN) if self.k >= 1 and self.ck <= 0 and not gliding and not moving and st.get("mode", "idle") == "idle" and self.a.on else None
        if still is not None and still == self.was:                            # nothing moves: nothing is drawn, it costs nothing
            if now - self.topped > 2:
                self.topped = now; self.a.top()
            return 0.05
        self.was = still
        if self.ck > 0 and self.card:
            f = self.face.card(now, st, self.card, L.ease(self.ck), int(self.card.get("shown", 9)), int(self.card.get("now", 0)), int(self.wide))
        else:
            f = self.face.bar(now, st, L.ease(self.k) if self.k < 1 else 1.0, int(self.wide) & ~1 if gliding else goal_w)
        self.place(f)
        busy = moving or self.k < 1 or 0 < self.ck < 1 or st.get("mode") in ("speak", "listen", "think") or self.ck > 0
        return 0.016 if moving or gliding or 0 < self.ck < 1 or self.k < 1 else 0.033 if busy else 0.08

    def circle(self, e, grown, gone, _):
        if e < 0 or e > gone or self.spot is None:
            self.b.hide(); return
        out = max(0.0, (e - (gone - 0.25)) / 0.25)
        grow = L.ease(e / grown) * (1 - L.ease(out)) if out else L.ease(e / grown)
        f = self.ring.frame(e + 1, max(0.02, grow), 1.0, min(1, grow * 1.2))
        self.b.show(f, self.spot[0] - self.ring.size / 2, self.spot[1] - self.ring.size / 2, self.spot[2])

    def fly(self, p, goal, back):
        f, x, y = comet((self.spot[0], self.spot[1]), goal, p, back, 5.2 * self.s, 1.5 * self.s)
        if f.shape[0] > 4 and f.shape[1] > 4:
            self.a.show(f, x, y)

    def run(self, parent=None):
        alive = time.time()
        while True:
            t = time.perf_counter()
            pump()
            try:
                wait = self.step()
            except Exception:
                log(traceback.format_exc()); wait = 0.5
            if L.fresh(self.link.get()):
                alive = time.time()
            elif time.time() - alive > 12:                          # JARVIS is closed: so am I
                return
            time.sleep(max(0.001, wait - (time.perf_counter() - t)))


def main():
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
    except Exception:
        pass
    test = "--test" in sys.argv
    k32.CreateMutexW.restype = H
    keep = k32.CreateMutexW(None, False, "JarvisBarTest" if test else "JarvisBarRunning")
    if ctypes.get_last_error() == 183:
        return
    ctypes.WinDLL("winmm").timeBeginPeriod(1)
    Show(test).run()
    del keep


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log(traceback.format_exc())
