"""COUNCIL_V113: the hologram room. Three cores of light: JARVIS, the phone's assistant and NUMBER THREE, who judges.
Reads one JSON object per line from the main program: topic, names, who (0 1 2, -1 nobody), text, secs, phase (open talk verdict), close.
Esc or a click closes only this picture; the talk goes on. Nothing is read from or written to the disk except the fonts."""
import json, math, os, sys, threading, time
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, D = 1280, 720, 2                                   # the light is painted small (640 x 360) and enlarged: soft and quick; the window stretches it
w, h = W // D, H // D
COL = [(255, 190, 40), (50, 50, 255), (255, 90, 190)]    # blue-green-red: cyan, red, violet
POS = [(w * .2, h * .46), (w * .8, h * .46), (w * .5, h * .36)]
S = {"names": ["JARVIS", "ULTRON", "NUMBER THREE"], "topic": "", "who": -1, "text": "", "secs": 1.0, "t": 0.0, "phase": "open", "closing": 0.0, "born": 0.0}
E = [0.0, 0.0, 0.0]                                      # how strongly each core glows now
FONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
rng = np.random.default_rng(3)
STARS = np.column_stack([rng.uniform(-1, 1, 260), rng.uniform(-1, 1, 260), rng.uniform(.1, 1, 260)])
DUST = [np.column_stack([rng.uniform(0, 2 * math.pi, 150), rng.uniform(.55, 1.25, 150), rng.uniform(-1, 1, 150), rng.uniform(.4, 1.5, 150)]) for _ in range(3)]
_fonts, _texts = {}, {}


def font(size, bold=False):
    k = (size, bold)
    if k not in _fonts:
        try:
            f = ImageFont.truetype(str(FONTS / "bahnschrift.ttf"), size)
            if bold:
                try: f.set_variation_by_name("Bold")
                except Exception: pass
        except OSError:
            f = ImageFont.load_default(size)
        _fonts[k] = f
    return _fonts[k]


def label(text, size, color, bold=False):
    """a line of writing as light (added to the picture); made once and kept"""
    size = int(size * W / 1920); k = (text, size, color, bold)
    if k not in _texts:
        if len(_texts) > 80:
            _texts.clear()
        f = font(size, bold); b = f.getbbox(text or " ")
        im = Image.new("RGB", (b[2] + 40, b[3] + 30)); ImageDraw.Draw(im).text((20, 10), text, font=f, fill=color[::-1])
        a = np.array(im)[:, :, ::-1]
        _texts[k] = cv2.add(a, (cv2.GaussianBlur(a, (0, 0), 9) * .8).astype(np.uint8))
    return _texts[k]


def put(img, a, cx, y, k=1.0):
    x = int(cx - a.shape[1] / 2); y = int(y)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + a.shape[1]), min(H, y + a.shape[0])
    if x1 <= x0 or y1 <= y0 or k <= .02:
        return
    p = a[y0 - y:y1 - y, x0 - x:x1 - x]
    img[y0:y1, x0:x1] = cv2.add(img[y0:y1, x0:x1], p if k >= .99 else (p * k).astype(np.uint8))


def lines(text, size, width):
    f, out, cur = font(size), [], ""
    for word in text.split():
        if cur and f.getlength(cur + " " + word) > width:
            out.append(cur); cur = word
        else:
            cur = (cur + " " + word).strip()
    return (out + [cur])[:4]


def core(im, i, t, e):
    x, y = POS[i]; c = COL[i]; r = 30 * (1 + .16 * e) * (1.12 if i == 2 else 1)
    voice = e * (.5 + .5 * abs(math.sin(t * 9.1) * math.sin(t * 5.3 + 1)))
    dim = lambda k: tuple(int(v * k) for v in c)
    d = DUST[i]; a = d[:, 0] + t * d[:, 3] * (.5 + e); q = r * d[:, 1] * (1 + .25 * voice)      # a ball of sparks that turns
    z = np.cos(a) * np.sqrt(1 - d[:, 2] ** 2); px = x + np.sin(a) * np.sqrt(1 - d[:, 2] ** 2) * q; py = y + d[:, 2] * q
    k = (.35 + .65 * (z + 1) / 2) * (.55 + .45 * e)
    ix, iy = px.astype(int), py.astype(int); ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
    im[iy[ok], ix[ok]] = np.maximum(im[iy[ok], ix[ok]], (np.array(c)[None] * k[ok][:, None]))
    for n, (rr, sp, wide) in enumerate(((1.45, .7, 100), (1.62, -.45, 60), (1.85, .3, 200))):                # rings
        s = math.degrees(t * sp * (1 + e)) + n * 70
        cv2.ellipse(im, (int(x), int(y)), (int(r * rr), int(r * rr)), 0, s, s + wide, dim(.5 + .4 * e), 1, cv2.LINE_AA)
        cv2.ellipse(im, (int(x), int(y)), (int(r * rr), int(r * rr)), 0, s + 180, s + 180 + wide * .5, dim(.35 + .3 * e), 1, cv2.LINE_AA)
    if e > .05:                                                                        # the voice as a ring of light
        th = np.linspace(0, 2 * math.pi, 90, endpoint=False)
        rr = r * (2.05 + .22 * voice * (np.sin(th * 9 + t * 11) * np.sin(th * 4 - t * 7)))
        cv2.polylines(im, [np.column_stack([x + rr * np.cos(th), y + rr * np.sin(th)]).astype(np.int32)], True, dim(e), 1, cv2.LINE_AA)
    if i == 2:                                                                         # Number Three is an eye
        look = 0 if S["who"] == 2 or S["who"] < 0 else (-1 if S["who"] == 0 else 1)
        cv2.ellipse(im, (int(x), int(y)), (int(r * .95), int(r * .55)), 0, 0, 360, dim(.8), 1, cv2.LINE_AA)
        cv2.circle(im, (int(x + look * r * .35), int(y + abs(look) * r * .12)), int(r * .3), dim(.9), -1, cv2.LINE_AA)
        cv2.circle(im, (int(x + look * r * .35), int(y + abs(look) * r * .12)), int(r * .12), (255, 255, 255), -1, cv2.LINE_AA)
    else:
        cv2.circle(im, (int(x), int(y)), int(r * (.3 + .14 * voice)), dim(.8), -1, cv2.LINE_AA)
        cv2.circle(im, (int(x), int(y)), int(r * (.16 + .1 * voice)), (255, 255, 255), -1, cv2.LINE_AA)


def beam(im, a, b, t, e, c):
    """a stream of light from the one who speaks"""
    (x0, y0), (x1, y1) = POS[a], POS[b]; n = 26; k = np.arange(n + 1) / n
    for j in range(3):
        off = np.sin(k * math.pi) * 9 * np.sin(k * 14 - t * 6 + j * 2.1)
        cv2.polylines(im, [np.column_stack([x0 + (x1 - x0) * k, y0 + (y1 - y0) * k + off]).astype(np.int32)], False, tuple(int(v * .32 * e) for v in c), 1, cv2.LINE_AA)
    for j in range(6):
        q = (t * .7 + j / 6) % 1; o = math.sin(q * math.pi) * 9 * math.sin(q * 14 - t * 6)
        cv2.circle(im, (int(x0 + (x1 - x0) * q), int(y0 + (y1 - y0) * q + o)), 2, tuple(int(v * e) for v in c), -1, cv2.LINE_AA)


def frame(t, now=None):
    now = time.time() if now is None else now
    im = np.zeros((h, w, 3), np.float32); im[:] = (9, 4, 3)
    z = (STARS[:, 2] - t * .035) % 1 + .06; x = (w / 2 + STARS[:, 0] / z * 90).astype(int); y = (h * .4 + STARS[:, 1] / z * 60).astype(int)
    ok = (x >= 0) & (x < w) & (y >= 0) & (y < h); im[y[ok], x[ok]] = (np.array((190, 150, 130))[None] * (1.06 - z[ok])[:, None])
    hz = int(h * .62)                                                                  # the floor of light
    for j in range(12):
        yy = int(hz + (h - hz) * ((j + t * .5 % 1) / 12) ** 2.2); g = (yy - hz) / (h - hz)
        cv2.line(im, (0, yy), (w, yy), (70 * g, 38 * g, 26 * g), 1)
    for j in range(-14, 15):
        cv2.line(im, (int(w / 2 + j * 14), hz), (int(w / 2 + j * 90), h), (34, 18, 13), 1, cv2.LINE_AA)
    who, past = S["who"], now - S["t"]
    for i in range(3):
        E[i] += ((1.0 if i == who else .12) - E[i]) * .14
    if S["phase"] == "verdict":
        for i in (0, 1):
            beam(im, i, 2, t, .9, COL[i])
        for j in range(3):                                                             # waves of the verdict
            q = past * .45 - j * .33
            if 0 < q < 1:
                cv2.circle(im, (int(POS[2][0]), int(POS[2][1])), int(30 + q * w * .6), tuple(int(v * (1 - q) * .8) for v in COL[2]), 1, cv2.LINE_AA)
    elif who in (0, 1):
        beam(im, who, 1 - who, t, E[who], COL[who]); beam(im, who, 2, t, E[who] * .6, COL[who])
    for i in range(3):
        core(im, i, t, E[i])
    im = im + cv2.GaussianBlur(im, (0, 0), 3) * .9 + cv2.resize(cv2.GaussianBlur(cv2.resize(im, (w // 4, h // 4), interpolation=cv2.INTER_AREA), (0, 0), 5), (w, h)) * 1.6
    out = cv2.resize(np.clip(im, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)
    put(out, label("T H E   C O U N C I L", 30, (150, 140, 130)), W / 2, 16)
    for j, l in enumerate(lines(S["topic"], 27, W * .62)[:2]):
        put(out, label(l, 40, (255, 245, 235), True), W / 2, 42 + j * 34)
    for i in range(3):
        put(out, label(S["names"][i].upper(), 34, COL[i], True), POS[i][0] * D, POS[i][1] * D + (152 if i < 2 else 146), .45 + .55 * E[i])
    if S["text"]:
        verdict = S["phase"] == "verdict"
        n = int(len(S["text"]) * min(1, (past + .15) / max(.6, S["secs"] * .85)))      # the words appear as they are spoken
        size, y0 = (54, H * .78) if verdict else (46, H * .78)
        if verdict:
            put(out, label("V E R D I C T", 32, COL[2], True), W / 2, y0 - 42)
        left = n
        for j, l in enumerate(lines(S["text"], int(size * W / 1920), W * .74)):
            if left <= 0:
                break
            full = label(l, size, (255, 250, 245) if verdict else tuple(int(150 + v * .41) for v in COL[max(0, who)]), verdict)
            part = l[:left]; left -= len(l) + 1
            x0 = int(W / 2 - full.shape[1] / 2); cut = int(20 + font(int(size * W / 1920), verdict).getlength(part)) if len(part) < len(l) else full.shape[1]
            put(out, full[:, :cut], x0 + cut / 2, y0 + j * (size * .66 + 13))
    k = min(1, (now - S["born"]) / .7) if S["born"] else 1
    if S["closing"]:
        k = max(0, 1 - (now - S["closing"]) / .8)
    if k < 1:                                                                          # it opens and closes like an old screen
        hh = max(2, int(H * k ** 1.5)); thin = cv2.resize(out, (W, hh)); out = np.zeros_like(out); out[(H - hh) // 2:(H - hh) // 2 + hh] = cv2.add(thin, np.full_like(thin, int(90 * (1 - k))))
    out[::3] = cv2.convertScaleAbs(out[::3], alpha=.84)                               # scan lines
    return out


def take(m):
    if m.get("close"):
        S["closing"] = S["closing"] or time.time(); return
    for k in ("names", "topic", "phase"):
        if k in m:
            S[k] = m[k]
    if "who" in m:
        S.update(who=int(m["who"]), text=str(m.get("text") or "")[:260], secs=float(m.get("secs") or 1), t=time.time())


def read():
    for l in sys.stdin:
        try:
            take(json.loads(l))
        except ValueError:
            pass
    take({"close": 1})


def main():
    import ctypes
    try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception: pass
    threading.Thread(target=read, daemon=True).start()
    N, gone = "The Council", [False]
    frame(0)                                               # everything is loaded before it opens
    while not S["topic"]:
        if S["closing"]:
            return
        time.sleep(.05)
    cv2.namedWindow(N, cv2.WINDOW_NORMAL); cv2.setWindowProperty(N, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN); cv2.setWindowProperty(N, cv2.WND_PROP_TOPMOST, 1)
    cv2.setMouseCallback(N, lambda e, *a: gone.__setitem__(0, True) if e == cv2.EVENT_LBUTTONDOWN else None)
    S["born"] = t0 = time.time()
    while not gone[0] and not (S["closing"] and time.time() - S["closing"] > .8) and time.time() - t0 < 400:
        a = time.time(); cv2.imshow(N, frame(a - t0))
        if cv2.waitKey(max(1, int(36 - (time.time() - a) * 1000))) & 255 == 27 or cv2.getWindowProperty(N, cv2.WND_PROP_VISIBLE) < 1:
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
