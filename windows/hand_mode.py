"""HAND MODE for JARVIS: the built-in camera watches your hand.

Gestures (all run on this computer, nothing is sent to the internet):
  point (index finger up)    -> move the real mouse cursor
  pinch (thumb + index)      -> click / hold to drag (drag files, windows, 3D models)
  two hands pinching         -> zoom (mouse wheel) in / out
  open palm  (hold)          -> show the dashboard
  fist       (hold)          -> hide the dashboard
  peace sign (hold)          -> screenshot
  thumbs up / thumbs down    -> answer YES / NO when JARVIS asks a question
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

# hand skeleton lines (MediaPipe 21-point hand)
BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11),
         (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]

GESTURE_NAMES = {"point": "POINT - moving cursor", "pinch": "PINCH - click / drag", "open": "OPEN PALM",
                 "fist": "FIST", "peace": "PEACE", "thumbs_up": "THUMBS UP", "thumbs_down": "THUMBS DOWN",
                 "zoom": "TWO-HAND ZOOM", "": "show your hand", "none": "hand seen"}


def _d(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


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
    if all(ext) and thumb:
        pose = "open"
    elif not any(ext):
        if thumb and lm[4].y < min(others_y) - 0.15 * scale:
            pose = "thumbs_up"
        elif thumb and lm[4].y > max(others_y) + 0.15 * scale:
            pose = "thumbs_down"
        else:
            pose = "fist"
    elif ext[0] and ext[1] and not ext[2] and not ext[3]:
        pose = "peace"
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
        frame_no = 0
        last_ts = 0
        try:
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.03)
                    continue
                frame = cv2.flip(frame, 1)          # mirror: move right = cursor right
                ts = max(last_ts + 1, int(time.time() * 1000))
                last_ts = ts
                res = det.detect_for_video(
                    mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)), ts)
                hands = res.hand_landmarks or []
                now = time.time()
                gesture = ""

                if len(hands) >= 2 and all(classify(h)[1] < 0.35 for h in hands[:2]):
                    # ---- two-hand zoom ----
                    self._release()
                    gesture = "zoom"
                    a, b = hands[0], hands[1]
                    dist = math.hypot((a[4].x + a[8].x - b[4].x - b[8].x) / 2, (a[4].y + a[8].y - b[4].y - b[8].y) / 2)
                    if zoom_prev is not None and abs(dist - zoom_prev) > 0.03:
                        user32.mouse_event(WHEEL, 0, 0, -120 if dist > zoom_prev else 120, 0)
                        zoom_prev = dist
                    elif zoom_prev is None:
                        zoom_prev = dist
                elif hands:
                    zoom_prev = None
                    lm = hands[0]
                    pose, pinch = classify(lm)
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
                            user32.SetCursorPos(int(sx), int(sy))
                            if pinching and not self._down:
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
                        need = {"open": 0.7, "fist": 0.7, "peace": 1.0, "thumbs_up": 0.4, "thumbs_down": 0.4}.get(pose)
                        if need and held > need and now - fired.get(pose, 0) > 2.5:
                            fired[pose] = now
                            self.log(f"DIAG: hand gesture {pose}")
                            if pose == "open" and self.on_show:
                                threading.Thread(target=self.on_show, daemon=True).start()
                            elif pose == "fist" and self.on_hide:
                                threading.Thread(target=self.on_hide, daemon=True).start()
                            elif pose == "peace" and self.on_screenshot:
                                threading.Thread(target=self.on_screenshot, daemon=True).start()
                            elif pose in ("thumbs_up", "thumbs_down"):
                                self.answer = (pose == "thumbs_up", now)
                else:
                    zoom_prev = None
                    point_since = 0.0
                    sx = sy = None
                    self._release()
                    pose_since = {"pose": "", "t": now}

                self.gesture = gesture
                # ---- small preview with the hand skeleton ----
                frame_no += 1
                if frame_no % 2 == 0:
                    small = cv2.resize(frame, (320, 240))
                    small = (small * 0.55).astype("uint8")
                    for h in hands:
                        pts = [(int(p.x * 320), int(p.y * 240)) for p in h]
                        for a, b in BONES:
                            cv2.line(small, pts[a], pts[b], (122, 224, 34), 2, cv2.LINE_AA)
                        for i, p in enumerate(pts):
                            cv2.circle(small, p, 4 if i in (4, 8) else 3,
                                       (255, 227, 79) if i in (4, 8) else (255, 255, 255), -1, cv2.LINE_AA)
                    ok, jpg = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 65])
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
