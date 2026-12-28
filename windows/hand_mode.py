"""HAND MODE for JARVIS (HAND_FIX_PATCH applied): the built-in camera watches your hand.

Gestures (all run on this computer, nothing is sent to the internet):
  point (index finger up)    -> move the real mouse cursor
  pinch (thumb + index)      -> click / hold to drag (drag files, windows, 3D models)
  two hands pinching         -> zoom (mouse wheel) in / out
  open palm  (hold)          -> show the dashboard
  fist       (hold)          -> hide the dashboard
  peace sign (hold)          -> screenshot
  thumbs up / thumbs down    -> answer YES / NO when JARVIS asks a question
PEACE_SCROLL_PATCH: peace sign moved up / down = scroll; held still 3 s = screenshot.
COPY_PASTE_PATCH: hold thumb up / down = scroll, three fingers = copy, four fingers = paste,
  pinch-hold-move = select words, pinch twice = select a word.
EASY_GESTURES_PATCH (replaces the 3-finger swipe and two-palm scroll in the lesson):
  three fingers, hand high / low   -> scroll up / down
  thumb left / right (hold)        -> back / forward
  L sign (index + thumb out, hold) -> show all windows
MORE_GESTURES_PATCH:
  both open palms up / down  -> scroll up / down
  three fingers + swipe      -> left = back, right = forward, up = Task View, down = desktop
  pinky only (hold)          -> right-click
  rock sign (index + pinky)  -> play / pause
  call-me sign (thumb + pinky) moved up / down -> volume up / down
"""
import base64
import ctypes
import math
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
MODEL = BASE / "models" / "hand_landmarker.task"

user32 = ctypes.windll.user32
LEFTDOWN, LEFTUP, WHEEL = 0x0002, 0x0004, 0x0800
RIGHTDOWN, RIGHTUP = 0x0008, 0x0010
VK = {"alt": 0x12, "shift": 0x10, "win": 0x5B, "tab": 0x09, "left": 0x25, "right": 0x27, "d": 0x44,
      "vol_up": 0xAF, "vol_down": 0xAE, "play": 0xB3, "ctrl": 0x11, "c": 0x43, "v": 0x56}


def press(*names):
    """Press keys together, e.g. press("alt", "left")."""
    codes = [VK[n] for n in names]
    ext = {VK["left"], VK["right"], VK["win"]}
    for c in codes:
        user32.keybd_event(c, 0, 1 if c in ext else 0, 0)
    for c in reversed(codes):
        user32.keybd_event(c, 0, (1 if c in ext else 0) | 2, 0)

# hand skeleton lines (MediaPipe 21-point hand)
BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
         (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]

GESTURE_NAMES = {"point": "POINT - moving cursor", "pinch": "PINCH - click / drag", "open": "OPEN PALM",
                 "fist": "FIST", "peace": "PEACE", "thumbs_up": "THUMBS UP", "thumbs_down": "THUMBS DOWN",
                 "zoom": "TWO-HAND ZOOM", "": "show your hand", "none": "hand seen",
                 "scroll": "TWO PALMS - scrolling", "three": "THREE FINGERS - swipe", "pinky": "PINKY - right-click",
                 "rock": "ROCK - play / pause", "callme": "CALL-ME - volume",
                 "three_up": "THREE FINGERS HIGH - scrolling up", "three_down": "THREE FINGERS LOW - scrolling down",
                 "thumb_left": "THUMB LEFT - back", "thumb_right": "THUMB RIGHT - forward",
                 "lsign": "L SIGN - all windows", "four": "FOUR FINGERS - paste",
                 "copy": "THREE FINGERS - copy", "scrollup": "THUMB UP held - scrolling up",
                 "scrolldown": "THUMB DOWN held - scrolling down",
                 "peace_up": "PEACE moving up - scrolling up", "peace_down": "PEACE moving down - scrolling down"}


def _lsign(lm, scale):
    """Index finger up and the thumb clearly sticking out sideways (an L)."""
    ix, iy = lm[8].x - lm[5].x, lm[8].y - lm[5].y
    tx, ty = lm[4].x - lm[2].x, lm[4].y - lm[2].y
    n = math.hypot(ix, iy) * math.hypot(tx, ty)
    if n < 1e-9:
        return False
    angle = math.degrees(math.acos(max(-1.0, min(1.0, (ix * tx + iy * ty) / n))))
    return angle > 55 and _d(lm[4], lm[5]) / scale > 0.75


def palm_open(lm):
    """All four fingers stretched (thumb not needed) - used for two-hand scrolling."""
    w = lm[0]
    return all(_d(w, lm[t]) > _d(w, lm[p]) * 1.15 for t, p in ((8, 6), (12, 10), (16, 14), (20, 18)))


ASPECT = [4 / 3]   # HAND_FIX_PATCH: picture width / height, set when the camera starts


def _d(a, b):
    return math.hypot((a.x - b.x) * ASPECT[0], a.y - b.y)


def classify(lm):
    """Return (pose, pinch_ratio) for one hand's 21 landmarks."""
    w = lm[0]
    scale = max(1e-6, _d(w, lm[9]))
    ext = [_d(w, lm[t]) > _d(w, lm[p]) * 1.15 for t, p in ((8, 6), (12, 10), (16, 14), (20, 18))]
    thumb = _d(lm[4], lm[5]) > 0.55 * scale and _d(lm[4], lm[17]) > _d(lm[2], lm[17]) * 1.1
    pinch = _d(lm[4], lm[8]) / scale
    # In a fist the thumb also touches the index finger: only a real pinch counts
    # (thumb tip away from the index knuckle, index finger not curled into the palm).
    if _d(lm[4], lm[5]) / scale < 0.3 or _d(w, lm[8]) / max(1e-6, _d(w, lm[6])) < 0.75:
        pinch = 9.0
    others_y = [lm[i].y for i in range(5, 21)]
    if all(ext) and (thumb or _d(lm[4], lm[9]) / scale >= 0.45):   # HAND_FIX_PATCH: relaxed thumb = open
        pose = "open"
    elif all(ext) and _d(lm[4], lm[9]) / scale < 0.45 and _d(lm[4], lm[13]) / scale < 0.6:   # HAND_FIX_PATCH
        pose = "four"                               # COPY_PASTE_PATCH: thumb folded into the palm
    elif not any(ext):
        if thumb and lm[4].y < min(others_y) - 0.15 * scale:
            pose = "thumbs_up"
        elif thumb and lm[4].y > max(others_y) + 0.15 * scale:
            pose = "thumbs_down"
        elif thumb and lm[4].x < min(lm[i].x for i in range(5, 21)) - 0.25 * scale:
            pose = "thumb_left"                     # EASY_GESTURES_PATCH (screen is mirrored: your left)
        elif thumb and lm[4].x > max(lm[i].x for i in range(5, 21)) + 0.25 * scale:
            pose = "thumb_right"
        else:
            pose = "fist"
    elif ext[0] and ext[1] and not ext[2] and not ext[3]:
        pose = "peace"
    elif ext[0] and ext[1] and ext[2] and not ext[3]:
        pose = "three"
    elif ext[0] and not ext[1] and not ext[2] and ext[3]:
        pose = "rock"
    elif not ext[0] and not ext[1] and not ext[2] and ext[3]:
        pose = "callme" if thumb else "pinky"
    elif ext[0] and not ext[1] and not ext[2] and not ext[3] and _lsign(lm, scale):
        pose = "lsign"                              # EASY_GESTURES_PATCH
    elif ext[0] and not ext[2] and not ext[3]:
        pose = "point"
    else:
        pose = "none"
    return pose, pinch


class HandMode:
    def __init__(self, log=print):
        self.log = log
        self.on = False
        self.preview = ""          # small JPEG (base64) with the skeleton drawn on it
        self.gesture = ""
        self.answer = None         # (True/False, time) from thumbs up / down
        self.on_show = self.on_hide = self.on_screenshot = None
        self._thread = None
        self._stop = threading.Event()
        self._down = False
        # HAND_LESSON_PATCH: in practice mode gestures are only detected, never performed
        self.practice = False
        self.seen = ("", 0.0)      # (gesture name, time) of the last gesture recognised
        self.lesson_info = None    # shown on the dashboard while the lesson runs
        self._pinch_on, self._pinch_last, self._pinch_at = False, 0.0, (None, None)   # COPY_PASTE_PATCH
        self._peace_prev, self._peace_acc, self._peace_moved = None, 0.0, False         # PEACE_SCROLL_PATCH
        self._recent, self._stable = [], ""                                            # HAND_FIX_PATCH

    def _smooth(self, pose):
        """HAND_FIX_PATCH: keep a pose only when it is seen in 3 of the last 5 frames."""
        self._recent = (self._recent + [pose])[-5:]
        best = max(set(self._recent), key=self._recent.count)
        if self._recent.count(best) >= 3:
            self._stable = best
        return self._stable or "none"

    def _act(self, name, fn=None):
        """Remember the gesture; do its action only outside practice mode."""
        self.seen = (name, time.time())
        if not self.practice and fn:
            fn()

    # ---------------- public ----------------
    def start(self):
        if self.on:
            return True
        if not MODEL.exists():
            self.log("DIAG: hand model missing")
            return False
        self._stop.clear()
        self._ready = threading.Event()
        self._ok = False
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(15)
        return self._ok

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)
        self._release()
        self.on = False
        self.preview = ""
        self.gesture = ""

    def take_answer(self, since):
        a = self.answer
        if a and a[1] >= since:
            self.answer = None
            return a[0]
        return None

    # ---------------- mouse ----------------
    def _release(self):
        if self._down:
            user32.mouse_event(LEFTUP, 0, 0, 0, 0)
            self._down = False

    # ---------------- main loop ----------------
    def _run(self):
        try:
            import cv2
            import mediapipe as mp
            from mediapipe.tasks.python import BaseOptions, vision
            opts = vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(MODEL)),
                running_mode=vision.RunningMode.VIDEO, num_hands=2,
                min_hand_detection_confidence=0.6, min_tracking_confidence=0.5)
            det = vision.HandLandmarker.create_from_options(opts)
            cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            if not cap.isOpened():
                raise RuntimeError("camera could not be opened")
        except Exception as error:
            self.log("DIAG: hand mode failed to start: " + repr(error))
            self._ready.set()
            return
        self.on = True
        self._ok = True
        self._ready.set()
        self.log("DIAG: hand mode camera started")

        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        sx = sy = None
        pose_since = {"pose": "", "t": 0.0}
        fired = {}
        point_since = 0.0
        zoom_prev = None
        scroll_prev, scroll_acc = None, 0.0
        swipe = None                      # (x, y, time) where the three-finger swipe started
        vol_prev = None
        frame_no = 0
        last_ts = 0
        try:
            while not self._stop.is_set():
                _t0 = time.time()                    # SPEED_UP_PATCH: about 20 checks a second is enough
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.03)
                    continue
                frame = cv2.flip(frame, 1)          # mirror: move right = cursor right
                ASPECT[0] = frame.shape[1] / max(1, frame.shape[0])   # HAND_FIX_PATCH
                ts = max(last_ts + 1, int(time.time() * 1000))
                last_ts = ts
                res = det.detect_for_video(
                    mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)), ts)
                hands = res.hand_landmarks or []
                now = time.time()
                gesture = ""

                if len(hands) >= 2 and all(palm_open(h) for h in hands[:2]):
                    # ---- MORE_GESTURES_PATCH: two open palms move up / down = scroll ----
                    self._release()
                    gesture = "scroll"
                    y = (hands[0][9].y + hands[1][9].y) / 2
                    if scroll_prev is not None:
                        scroll_acc += scroll_prev - y          # hands up -> positive -> scroll up
                        while abs(scroll_acc) >= 0.02:
                            step = 1 if scroll_acc > 0 else -1
                            self._act("scroll_up" if step > 0 else "scroll_down",
                                      lambda st=step: user32.mouse_event(WHEEL, 0, 0, 120 * st, 0))
                            scroll_acc -= 0.02 * step
                    scroll_prev = y
                elif len(hands) >= 2 and all(classify(h)[1] < 0.35 for h in hands[:2]):
                    # ---- two-hand zoom ----
                    scroll_prev, scroll_acc = None, 0.0
                    self._release()
                    gesture = "zoom"
                    a, b = hands[0], hands[1]
                    dist = math.hypot((a[4].x + a[8].x - b[4].x - b[8].x) / 2, (a[4].y + a[8].y - b[4].y - b[8].y) / 2)
                    if zoom_prev is not None and abs(dist - zoom_prev) > 0.03:
                        self._act("zoom", lambda dd=dist, zp=zoom_prev: user32.mouse_event(WHEEL, 0, 0, -120 if dd > zp else 120, 0))
                        zoom_prev = dist
                    elif zoom_prev is None:
                        zoom_prev = dist
                elif hands:
                    zoom_prev = None
                    scroll_prev, scroll_acc = None, 0.0
                    lm = hands[0]
                    pose, pinch = classify(lm)
                    pose = self._smooth(pose)                  # HAND_FIX_PATCH
                    # pinch with hysteresis
                    pinching = pinch < (0.42 if self._down else 0.28)
                    cursor_on = pose == "point" or pinching or self._down
                    if cursor_on:
                        if not point_since:
                            point_since = now
                        gesture = "pinch" if pinching else "point"
                        if now - point_since > 0.2:
                            k = lm[5]                       # index knuckle: steady while pinching
                            tx = min(max((k.x - 0.3) / 0.5, 0), 1) * (sw - 1)
                            ty = min(max((k.y - 0.42) / 0.4, 0), 1) * (sh - 1)
                            if sx is None:
                                sx, sy = tx, ty
                            speed = math.hypot(tx - sx, ty - sy)
                            alpha = min(0.75, 0.18 + speed / 400)
                            sx += (tx - sx) * alpha
                            sy += (ty - sy) * alpha
                            if not self.practice:
                                user32.SetCursorPos(int(sx), int(sy))
                            if not pinching and now - point_since > 0.6:
                                self.seen = ("point", now)
                            if pinching and not self._pinch_on:        # COPY_PASTE_PATCH: a new pinch
                                if now - self._pinch_last < 0.7:
                                    self.seen = ("word", now)
                                self._pinch_last, self._pinch_on, self._pinch_at = now, True, (sx, sy)
                            elif not pinching:
                                self._pinch_on = False
                            if pinching and now - self._pinch_last > 0.6 and self._pinch_at[0] is not None and \
                                    math.hypot(sx - self._pinch_at[0], sy - self._pinch_at[1]) > 60:
                                self.seen = ("select", now)
                            if pinching and not self._down:
                                if self.seen[0] not in ("word", "select") or now - self.seen[1] > 0.3:
                                    self.seen = ("pinch", now)
                                if not self.practice:
                                    user32.mouse_event(LEFTDOWN, 0, 0, 0, 0)
                                    self._down = True
                            elif not pinching and self._down:
                                self._release()
                    else:
                        point_since = 0.0
                        sx = sy = None
                        self._release()
                        gesture = pose if pose != "none" else "none"
                        # ---- hold gestures ----
                        if pose != pose_since["pose"]:
                            pose_since = {"pose": pose, "t": now}
                        held = now - pose_since["t"]
                        # ---- MORE_GESTURES_PATCH: three-finger swipe ----
                        c = lm[9]
                        if False:                 # COPY_PASTE_PATCH: three fingers is COPY now (old height scroll off)
                            gesture = "three"
                            if c.y < 0.40 or c.y > 0.62:
                                up = c.y < 0.40
                                far = (0.40 - c.y) if up else (c.y - 0.62)
                                gesture = "three_up" if up else "three_down"
                                amount = int(30 + far * 500)           # further away = faster
                                self._act("scroll_up" if up else "scroll_down",
                                          lambda a=amount, u=up: user32.mouse_event(WHEEL, 0, 0, a if u else -a, 0))
                            swipe = None
                        elif False:               # the old 3-finger swipe (kept, switched off)
                            if swipe is None:
                                swipe = (c.x, c.y, now)
                            dx, dy = c.x - swipe[0], c.y - swipe[1]
                            if now - swipe[2] > 0.9:
                                swipe = (c.x, c.y, now)          # too slow: start again from here
                            elif max(abs(dx), abs(dy)) > 0.16 and now - fired.get("swipe", 0) > 1.0:
                                fired["swipe"] = now
                                if abs(dx) > abs(dy):
                                    name = "right" if dx > 0 else "left"
                                    self._act("swipe_" + name, lambda n=name: press("alt", n))   # forward / back
                                else:
                                    name = "up" if dy < 0 else "down"
                                    self._act("swipe_" + name, (lambda: press("win", "tab")) if name == "up"
                                              else (lambda: press("win", "d")))
                                self.log(f"DIAG: hand gesture swipe {name}")
                                swipe = None
                        else:
                            swipe = None
                        # ---- MORE_GESTURES_PATCH: call-me sign moved up / down = volume ----
                        if pose == "callme":
                            if vol_prev is None:
                                vol_prev = c.y
                            elif abs(c.y - vol_prev) > 0.035:
                                key = "vol_up" if c.y < vol_prev else "vol_down"
                                self._act("volume_up" if key == "vol_up" else "volume_down",
                                          lambda k=key: (press(k), press(k)))
                                vol_prev = c.y
                        else:
                            vol_prev = None
                        # PEACE_SCROLL_PATCH: move the peace sign up / down = scroll
                        if pose == "peace":
                            py = (lm[8].y + lm[12].y) / 2
                            if self._peace_prev is not None:
                                self._peace_acc += self._peace_prev - py      # hand up -> positive -> scroll up
                                while abs(self._peace_acc) >= 0.018:
                                    stp = 1 if self._peace_acc > 0 else -1
                                    self._peace_moved = True
                                    gesture = "peace_up" if stp > 0 else "peace_down"
                                    self._act("scroll_up" if stp > 0 else "scroll_down",
                                              lambda st=stp: user32.mouse_event(WHEEL, 0, 0, 120 * st, 0))
                                    self._peace_acc -= 0.018 * stp
                            self._peace_prev = py
                        else:
                            self._peace_prev, self._peace_acc, self._peace_moved = None, 0.0, False
                        need = {"open": 0.7, "fist": 0.7, "peace": 3.0, "thumbs_up": 0.4, "thumbs_down": 0.4,
                                "pinky": 0.5, "rock": 0.8, "thumb_left": 0.5, "thumb_right": 0.5, "lsign": 0.8,
                                "three": 0.7, "four": 0.7}.get(pose)
                        # COPY_PASTE_PATCH: keep holding thumb up / down = scroll (faster the longer you hold)
                        if pose in ("thumbs_up", "thumbs_down") and held > 0.9:
                            up = pose == "thumbs_up"
                            gesture = "scrollup" if up else "scrolldown"
                            amount = int(min(300, 60 + 90 * (held - 0.9)))
                            self._act("scroll_up" if up else "scroll_down",
                                      lambda a=amount, u=up: user32.mouse_event(WHEEL, 0, 0, a if u else -a, 0))
                        if pose == "peace" and self._peace_moved:
                            need = None                    # it was a scroll, not a screenshot
                        if need and held > need and now - fired.get(pose, 0) > 2.5:
                            fired[pose] = now
                            self.log(f"DIAG: hand gesture {pose}")
                            self.seen = ({"three": "copy", "four": "paste"}.get(pose, pose), now)
                            if self.practice:
                                pass
                            elif pose == "open" and self.on_show:
                                threading.Thread(target=self.on_show, daemon=True).start()
                            elif pose == "fist" and self.on_hide:
                                threading.Thread(target=self.on_hide, daemon=True).start()
                            elif pose == "peace" and self.on_screenshot:
                                threading.Thread(target=self.on_screenshot, daemon=True).start()
                            elif pose == "pinky":
                                user32.mouse_event(RIGHTDOWN, 0, 0, 0, 0)
                                user32.mouse_event(RIGHTUP, 0, 0, 0, 0)
                            elif pose == "rock":
                                press("play")
                            elif pose == "thumb_left":
                                press("alt", "left")
                            elif pose == "thumb_right":
                                press("alt", "right")
                            elif pose == "lsign":
                                press("win", "tab")
                            elif pose == "three":
                                press("ctrl", "c")
                            elif pose == "four":
                                press("ctrl", "v")
                            elif pose in ("thumbs_up", "thumbs_down"):
                                self.answer = (pose == "thumbs_up", now)
                else:
                    zoom_prev = None
                    scroll_prev, scroll_acc, swipe, vol_prev = None, 0.0, None, None
                    point_since = 0.0
                    sx = sy = None
                    self._release()
                    pose_since = {"pose": "", "t": now}
                    self._recent, self._stable = [], ""   # HAND_FIX_PATCH: hand gone
                    self._peace_prev, self._peace_acc, self._peace_moved = None, 0.0, False   # PEACE_SCROLL_PATCH: hand gone

                self.gesture = gesture
                # ---- small preview with the hand skeleton ----
                frame_no += 1
                _spare = 0.05 - (time.time() - _t0)
                if _spare > 0:
                    time.sleep(_spare)
                if frame_no % 3 == 0:                # SPEED_UP_PATCH: preview picture 6-7 times a second
                    small = cv2.resize(frame, (320, 240))
                    small = (small * 0.55).astype("uint8")
                    for h in hands:
                        pts = [(int(p.x * 320), int(p.y * 240)) for p in h]
                        for a, b in BONES:
                            cv2.line(small, pts[a], pts[b], (122, 224, 34), 2, cv2.LINE_AA)
                        for i, p in enumerate(pts):
                            cv2.circle(small, p, 4 if i in (4, 8) else 3,
                                       (255, 227, 79) if i in (4, 8) else (255, 255, 255), -1, cv2.LINE_AA)
                    ok, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 55])
                    if ok:
                        self.preview = base64.b64encode(jpg.tobytes()).decode("ascii")
        except Exception as error:
            self.log("DIAG: hand mode error: " + repr(error))
        finally:
            self._release()
            cap.release()
            try:
                det.close()
            except Exception:
                pass
            self.on = False
            self.log("DIAG: hand mode camera stopped")
