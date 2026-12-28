"""OWNER_AUTH_PATCH: face unlock for JARVIS (optional; voice alone still works).
Models: OpenCV Zoo YuNet (face finder) + SFace (face print), in models/face/.
The owner's face print is kept ONLY on this pen drive (owner_face.npy). It is never uploaded or sent to Gemini.
"""
import threading, time
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent
DET = BASE / "models" / "face" / "face_detection_yunet_2023mar.onnx"
REC = BASE / "models" / "face" / "face_recognition_sface_2021dec.onnx"
STORE = BASE / "owner_face.npy"
MATCH = 0.40            # SFace cosine: same person is usually 0.45-0.8, others below 0.3
_LOCK = threading.Lock()
_M = {}


def available():
    try:
        import cv2
        return DET.exists() and REC.exists() and hasattr(cv2, "FaceDetectorYN")
    except Exception:
        return False


def enrolled(store=STORE):
    return Path(store).exists()


def _models():
    if not _M:
        import cv2
        _M["det"] = cv2.FaceDetectorYN.create(str(DET), "", (320, 320), 0.8, 0.3, 50)
        _M["rec"] = cv2.FaceRecognizerSF.create(str(REC), "")
    return _M["det"], _M["rec"]


def embed(frame):
    """Face print (128 numbers) of the biggest face in the picture, or None."""
    det, rec = _models()
    h, w = frame.shape[:2]
    det.setInputSize((w, h))
    _, faces = det.detect(frame)
    if faces is None or len(faces) == 0:
        return None
    face = max(faces, key=lambda f: f[2] * f[3])
    if face[2] < 60 or face[3] < 60:                  # too far away / too small to trust
        return None
    feat = rec.feature(rec.alignCrop(frame, face)).flatten().astype(np.float32)
    return feat / (np.linalg.norm(feat) + 1e-9)


def capture(count=6, secs=2.0, camera=0):
    """Open the webcam briefly, take `count` pictures over `secs`, and close it again."""
    import cv2
    frames = []
    with _LOCK:
        cap = cv2.VideoCapture(camera, cv2.CAP_DSHOW)
        try:
            if not cap.isOpened():
                return frames
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            for _ in range(5):                       # first pictures are often dark while the camera wakes up
                cap.read()
            gap = secs / max(1, count)
            for _ in range(count):
                ok, f = cap.read()
                if ok and f is not None:
                    frames.append(f)
                time.sleep(gap)
        finally:
            cap.release()
    return frames


def enroll(frames, store=STORE):
    """Save the owner's face prints. Returns how many good pictures were used."""
    prints = [e for e in (embed(f) for f in frames) if e is not None]
    if len(prints) < 2:
        return 0
    np.save(store, np.stack(prints))
    return len(prints)


def forget(store=STORE):
    try:
        Path(store).unlink()
        return True
    except FileNotFoundError:
        return False


def score_frames(frames, store=STORE):
    if not enrolled(store):
        return 0.0
    owner = np.load(store)
    best = 0.0
    for f in frames:
        e = embed(f)
        if e is not None:
            best = max(best, float(np.max(owner @ e)))
    return best


def verify(timeout=2.5, store=STORE):
    """Look through the webcam for up to `timeout` s. Returns (is_owner, best_score)."""
    if not enrolled(store) or not available():
        return False, 0.0
    import cv2
    owner = np.load(store)
    best, end = 0.0, time.time() + timeout
    with _LOCK:
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        try:
            if not cap.isOpened():
                return False, 0.0
            while time.time() < end:
                ok, f = cap.read()
                if not ok or f is None:
                    continue
                e = embed(f)
                if e is not None:
                    best = max(best, float(np.max(owner @ e)))
                    if best >= MATCH:
                        break
        finally:
            cap.release()
    return best >= MATCH, best
