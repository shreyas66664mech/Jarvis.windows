"""NAMES_PATCH: the code on the laptop's screen that the JARVIS app on the phone scans, so both can call each other.

OWNERLINK_V1: the code is NOT the key of the locked line. It holds a password for one use, good for 2 minutes. With it the phone and
this program agree on a new secret key (ECDH), which never travels: a photo of the code is worth nothing. The first phone becomes the
owner of this JARVIS. When another phone scans a code later, the owner's phone is asked first (jarvis_gate); no answer means no.
The key lives in phone_link.json on this drive: the phone then works with every computer that runs this drive."""
import base64, ctypes, json, os, secrets, threading, time
from ctypes import wintypes

SHOW = 120
S = {"until": 0.0, "done": 0.0, "phone": "", "png": "", "note": "", "noted": 0.0, "turn": 0}
B = {"bridge": None, "speak": None, "log": lambda m: None}
_lock = threading.RLock()


def start(bridge, speak, log):
    B.update(bridge=bridge, speak=speak, log=log)


def _guest():
    b = B["bridge"]
    return bool(b and b.guest)


def _save(k, phone):
    """this phone is the owner from now on"""
    import jarvis_call as C
    tmp = C.LINK.with_suffix(".tmp")
    tmp.write_text(json.dumps({"key": base64.b64encode(k).decode(), "phone": phone, "since": time.strftime("%Y-%m-%d")}), encoding="utf-8")
    os.replace(tmp, C.LINK)


def owned():
    """the name of the owner's phone, "" when there is no owner yet"""
    import jarvis_call as C
    try:
        return str(json.loads(C.LINK.read_text(encoding="utf-8")).get("phone") or "your phone")
    except (OSError, ValueError, AttributeError):
        return ""


def _note(text):
    S.update(note=text, noted=time.time())


def agree(once, theirs):
    """(our half, the new key): both sides compute the same key, nobody who listens can"""
    from cryptography.hazmat.primitives import hashes, serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    pub = ser.load_der_public_key(base64.b64decode(theirs, validate=True))
    if not isinstance(pub, ec.EllipticCurvePublicKey) or pub.curve.name != "secp256r1":
        raise ValueError("wrong kind of key")
    me = ec.generate_private_key(ec.SECP256R1())
    k = HKDF(algorithm=hashes.SHA256(), length=32, salt=once, info=b"jarvis owner 1").derive(me.exchange(ec.ECDH(), pub))
    return base64.b64encode(me.public_key().public_bytes(ser.Encoding.DER, ser.PublicFormat.SubjectPublicKeyInfo)).decode(), k


def _joined(once, turn, m):
    """a phone scanned the code of this turn"""
    import hashlib, hmac, jarvis_call as C, jarvis_gate as G
    with _lock:
        if m.get("k") != "join" or S["turn"] != turn or not is_open():
            return
        S["turn"] += 1                                           # one code, one phone
        hide()
    wire, name = C.Line(once, C.RELAY), G.clean(m.get("name")) or "a phone"
    old = C.line()
    right = base64.b64encode(hmac.new(old.key, b"again" + once, hashlib.sha256).digest()) if old else b""
    same = bool(old) and any(hmac.compare_digest(str(m.get(p) or "").encode(), right) for p in ("proof", "proof2"))      # proof2: the key before a connection that was never finished
    if C.LINK.exists() and not same:
        B["log"]("DIAG: connect: another phone wants to connect, the owner's phone is asked")
        _note(f"{name} wants to connect. I am asking the owner's phone.")
        wire.send("pc", {"k": "wait"})
        yes = G.ask(old.key, "phone", name, relay=C.RELAY) if old else None
        if not yes:
            wire.send("pc", {"k": "no"})
            B["log"]("DIAG: connect: refused")
            _note(f"Refused: the owner's phone did not allow {name}.")
            if B["speak"]:
                threading.Thread(target=B["speak"], args=("I did not connect that phone. My owner did not allow it.",), daemon=True).start()
            return
    try:
        half, k = agree(once, str(m.get("p") or ""))
    except Exception as e:
        B["log"]("DIAG: connect: bad half: " + type(e).__name__); wire.send("pc", {"k": "no"}); return
    ln, end = C.Line(k, C.RELAY), time.time() + 60

    def got(x):
        with _lock:
            first = C._LINE[0] is not ln
            if first:
                if x.get("k") != "paired" or time.time() > end or C._LINE[0] is not old:      # somebody else became the owner in between
                    return
                _save(k, name)                                   # only now: the phone has the same key
                C._LINE[0], ln.mine = ln, True
                try:
                    G.allow(C.BASE, G.computer(), os.environ.get("COMPUTERNAME"))
                except OSError as e:
                    B["log"]("DIAG: connect: computer list: " + type(e).__name__)
        if first and not same:
            _owner_name(m.get("owner"))
        C._from_phone(x)
    ln.on = True
    C._BRIDGE[0] = C._BRIDGE[0] or B["bridge"]
    threading.Thread(target=ln.listen, args=("ph", got), kwargs={"stop": lambda: C._LINE[0] is not ln and time.time() > end or ln.gone()}, daemon=True, name="JARVIS-Phone").start()
    wire.send("pc", {"k": "yes", "p": half, "name": os.environ.get("COMPUTERNAME") or "Laptop"})


def forget():
    """the owner's phone is lost: there is no owner's phone any more. The caller has checked the owner's voice."""
    import jarvis_call as C
    with _lock:
        S["turn"] += 1
        hide()
        C.LINK.unlink(missing_ok=True)
        C._LINE[0] = None
    B["log"]("DIAG: connect: the owner's phone was forgotten")


def _owner_name(n):
    """the owner of the phone is the owner of this JARVIS too, so it uses the same name"""
    import jarvis_names as N
    n = " ".join(str(n or "").split())[:20]
    if n and n.replace(" ", "").isalpha() and n.casefold() not in N.TITLES and n != N.owner():
        N.D["owner"] = n
        N._save()


def picture(k):
    """the code as a PNG (bytes)"""
    import cv2, numpy as np
    q = cv2.QRCodeEncoder.create().encode("JARVIS-LINK:2:" + base64.b64encode(k).decode())
    q = cv2.copyMakeBorder(q, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255) if q[0, 0] < 128 else cv2.copyMakeBorder(q, 3, 3, 3, 3, cv2.BORDER_CONSTANT, value=255)
    big = cv2.resize(q, None, fx=12, fy=12, interpolation=cv2.INTER_NEAREST)
    return cv2.imencode(".png", np.asarray(big))[1].tobytes()


def is_open():
    return time.time() < S["until"]


def _hidden(on):
    """leave the dashboard out of every picture of the screen while the code is on it"""
    u, me, hit = ctypes.windll.user32, os.getpid(), []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(pid))
        t = ctypes.create_unicode_buffer(40)
        u.GetWindowTextW(wintypes.HWND(h), t, 40)
        if pid.value == me and t.value == "JARVIS":
            hit.append(bool(u.SetWindowDisplayAffinity(wintypes.HWND(h), 0x11 if on else 0)))
        return True
    u.EnumWindows(each, 0)
    return bool(hit) and all(hit)


def show(say=True):
    """opens the code. Returns (ok, what to say)"""
    if _guest():
        return False, "Only my owner can connect a phone."
    with _lock:
        import jarvis_call as C
        k = secrets.token_bytes(32)
        S["turn"] += 1
        turn, wire = S["turn"], C.Line(k, C.RELAY)
        _note("")
        png = "data:image/png;base64," + base64.b64encode(picture(k)).decode()
        first = not is_open()
        if not _hidden(True):
            B["log"]("DIAG: connect: the window could not be left out of screen pictures")
        S.update(until=time.time() + SHOW, done=0.0, phone="", png=png)
    threading.Thread(target=wire.listen, args=("ph", lambda m: _joined(k, turn, m)), kwargs={"stop": lambda: S["turn"] != turn or not is_open(), "cap": 4}, daemon=True, name="JARVIS-Join").start()
    if first:
        threading.Thread(target=_mind, daemon=True, name="JARVIS-Connect").start()
    B["log"]("DIAG: connect: the code is shown")
    if B["bridge"] and not B["bridge"].dashboard_visible:
        B["bridge"].show_dashboard()
    return True, "Open JARVIS on your phone, choose connect to laptop, and scan this code."


def _mind():
    while is_open() and not _guest():
        time.sleep(0.3)
    hide()


def hide():
    with _lock:
        S.update(until=0.0, png="")
        _hidden(False)


def code():
    """for the dashboard page only: the picture while it may be seen"""
    return S["png"] if is_open() and not _guest() else ""


def state():
    """no secret in here: how long the code stays, and which phone was just connected"""
    return {"left": max(0, int(S["until"] - time.time())), "turn": S["turn"], "phone": S["phone"] if time.time() - S["done"] < 12 else "",
            "note": S["note"] if time.time() - S["noted"] < 100 else "", "owner": owned()}


def paired(m):
    """the phone scanned the code (this message was locked with the key, so it is the owner's phone)"""
    import jarvis_call as C
    name = " ".join("".join(c for c in str(m.get("text") or "") if c.isprintable()).split())[:40] or "Your phone"
    C._send(k="linked", name=os.environ.get("COMPUTERNAME") or "Laptop")
    asked = time.time() - S["done"] > 15                         # the phone may say it twice
    hide()
    _note("")
    S.update(done=time.time(), phone=name)
    B["log"]("DIAG: connect: a phone was connected")
    b = B["bridge"]
    if b:
        b.update_state(message=f"Your phone is connected. ({name})")
    if asked and B["speak"]:
        threading.Thread(target=B["speak"], args=("Your phone is connected. It is my owner now. No other phone can connect unless you allow it.",), daemon=True).start()
