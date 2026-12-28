"""LIVE_PATCH: during a call the owner's phone shows this screen live.
The picture goes straight from this laptop to the phone (UDP), never through a website. Every packet is locked with a fresh key (AES-GCM)
that is sent to the phone inside the locked line of jarvis_call.py. Nothing is opened on this laptop: it only talks to the phone that answered.
Only the parts of the screen that changed are sent, and the phone says which parts have arrived."""
import ctypes, io, json, os, socket, struct, threading, time

W, TILE, PART = 1280, 80, 1100
NOW = [None]


def _log(m):
    import jarvis_power
    jarvis_power._log("live: " + m)


def _stun(s, host, port):
    """our address as the internet sees it"""
    a = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_DGRAM)[0][4]
    tid = os.urandom(12); s.settimeout(1.5)
    for _ in range(2):
        s.sendto(struct.pack(">HHI", 1, 0, 0x2112A442) + tid, a)
        try:
            d, _a = s.recvfrom(900)
        except OSError:
            continue
        i = 20
        while d[8:20] == tid and i + 12 <= len(d):
            t, n = struct.unpack(">HH", d[i:i + 4])
            if t == 0x20:
                return socket.inet_ntoa(struct.pack(">I", struct.unpack(">I", d[i + 8:i + 12])[0] ^ 0x2112A442)), struct.unpack(">H", d[i + 6:i + 8])[0] ^ 0x2112
            i += 4 + n + (-n % 4)
    return None


def _lan():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9)); return s.getsockname()[0]          # sends nothing, only asks Windows which address it would use
    except OSError:
        return ""
    finally:
        s.close()


def grab():
    from PIL import ImageGrab
    import jarvis_arrow
    with jarvis_arrow.real():
        return ImageGrab.grab()


class Camera:
    """CAMERA_PATCH: the laptop's camera; its light is on as long as it is used"""
    def __init__(self):
        import cv2
        self.cv2, self.cap = cv2, cv2.VideoCapture(0, cv2.CAP_DSHOW)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280); self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.ok = self.cap.isOpened() and any(self.cap.read()[0] for _ in range(10))
        self.soft = None

    def grab(self):
        from PIL import Image
        good, f = self.cap.read()
        if not good:
            raise OSError("camera")
        f = self.cv2.resize(f, (640, f.shape[0] * 640 // f.shape[1] // 2 * 2), interpolation=self.cv2.INTER_AREA).astype("float32")
        if self.soft is None or self.soft.shape != f.shape:
            self.soft = f
        move = self.cv2.blur(abs(f - self.soft).max(axis=2), (9, 9))[..., None]          # quiet places are averaged: less grain, less data
        k = (move / 12).clip(.15, 1)
        self.soft = self.soft + (f - self.soft) * k
        return Image.fromarray(self.soft.clip(0, 255).astype("uint8")[..., ::-1])

    def close(self):
        self.cap.release()


class Live:
    w, limit, gap, what, close = W, 8, .15, "screen", staticmethod(lambda: None)

    def __init__(self, send, alive, grab=grab, touch=lambda: None):
        self.send, self.alive, self.grab, self.touch = send, alive, grab, touch
        self.key, self.offer = os.urandom(32), None
        self.got_offer, self.ready, self.over = threading.Event(), threading.Event(), threading.Event()
        self.n, self.peer, self.last, self.acks, self.seen = 0, None, 0.0, b"", 0
        self.rate, self.sent, self.mark = 260_000, 0, (0, 0)
        self.stats = {"packets": 0, "bytes": 0, "frames": 0}

    # ---- packets
    def _pack(self, data):
        self.n += 1
        c = struct.pack(">Q", self.n)
        return c + self.box.encrypt(b"pc\0\0" + c, data, None)

    def _out(self, data, to=None):
        p = self._pack(data)
        try:
            self.s.sendto(p, to or self.peer)
        except OSError:
            pass
        self.stats["packets"] += 1; self.stats["bytes"] += len(p)
        return len(p)

    def _in(self):
        while not self.over.is_set():
            try:
                d, a = self.s.recvfrom(2000)
            except socket.timeout:
                continue
            except OSError:
                if self.over.is_set():
                    return
                time.sleep(.01); continue
            try:
                c = struct.unpack(">Q", d[:8])[0]
                m = self.box.decrypt(b"ph\0\0" + d[:8], d[8:], None)
            except Exception:
                continue                                        # not from our phone
            if c <= self.seen:
                continue
            self.seen, self.peer, self.last = c, a, time.time()
            self.ready.set()
            if m[0] == 4:
                self._pace(struct.unpack(">I", m[1:5])[0]); self.acks = m[5:]
            elif m[0] == 5:
                self.over.set()

    def _pace(self, received):
        """packets get lost: send slower; all arrive: send faster"""
        s0, r0 = self.mark
        if self.n - s0 < 60:
            return
        lost = 1 - (received - r0) / max(1, self.n - s0)
        self.mark = (self.n, received)
        self.rate = max(40_000, self.rate * .7) if lost > .12 else min(500_000, self.rate * 1.15)

    # ---- the connection
    def connect(self):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        self.box = AESGCM(self.key)
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.s.ioctl(0x9800000C, False)                      # Windows: a refused packet must not break the socket
        except (OSError, ValueError, AttributeError):
            pass
        self.s.bind(("", 0))
        pub = None
        for h, p in (("stun.l.google.com", 19302), ("stun.cloudflare.com", 3478)):
            try:
                pub = _stun(self.s, h, p)
            except OSError:
                pub = None
            if pub:
                break
        me = [[_lan(), self.s.getsockname()[1]]] + ([list(pub)] if pub else [])
        self.s.settimeout(.5)
        if not self.send({"key": self.key.hex(), "at": me}):
            return False
        threading.Thread(target=self._in, daemon=True).start()
        if not self.got_offer.wait(15):
            _log("the phone did not answer"); return False
        end = time.time() + 12
        while not self.ready.is_set() and time.time() < end and not self.over.is_set():
            for a in self.offer:
                self._out(b"\x03" + bytes(6), tuple(a))
            self.ready.wait(.2)
        return self.ready.is_set()

    def answer(self, text):
        import ipaddress
        good = []
        for ip, port in json.loads(text)["at"][:4]:
            a = ipaddress.ip_address(str(ip))
            if a.version == 4 and not a.is_loopback and not a.is_multicast and 1023 < int(port) < 65536:
                good.append((str(a), int(port)))
        self.offer = good
        self.got_offer.set()

    # ---- the picture
    def run(self):
        import numpy as np
        from PIL import Image
        import jarvis_arrow as ARROW
        old = ver = born = None
        wait, tiles, budget, tick, hello, arrow, shot = {}, {}, 0.0, time.time(), 0.0, None, 0.0
        sw, sh = ARROW.screen()
        try:
            while not self.over.is_set() and self.alive() and time.time() - self.last < 10:
                t = time.time()
                budget = min(self.rate * .25, budget + (t - tick) * self.rate); tick = t
                x, y = ARROW.where()
                a = (max(0, min(65535, x * 65535 // sw)), max(0, min(65535, y * 65535 // sh)), 1 if ctypes.windll.user32.GetAsyncKeyState(1) & 0x8000 else 0)
                if self.what == "screen" and (a != arrow or t - hello > 1):
                    arrow = a; self._out(struct.pack(">BHHB", 2, *a))
                if t - shot > self.gap:
                    shot = t
                    try:
                        im = self.grab()
                    except OSError:
                        im = None                                # locked, or the Windows permission screen
                    if im is not None:
                        W = self.w
                        h = im.height * W // im.width // 2 * 2
                        rows, cols = -(-h // TILE), W // TILE
                        small = np.zeros((rows * TILE, W, 3), np.uint8)
                        small[:h] = np.asarray(im.convert("RGB").resize((W, h), Image.BILINEAR, reducing_gap=2.0))
                        if old is None or old.shape != small.shape:
                            old, ver, born = np.full_like(small, 0), [0] * (rows * cols), True
                        cut = lambda z: z.reshape(rows, TILE, cols, TILE, 3)
                        d = (np.abs(cut(small).astype(np.int16) - cut(old)).max(axis=(1, 3, 4)) > self.limit).ravel()
                        if born:
                            d[:] = True; born = False
                        ids = np.flatnonzero(d)
                        for i in ids:
                            r, c = divmod(int(i), cols)
                            tiles.pop(int(i), None)              # a newer picture of this place goes to the end of the row
                            tiles[int(i)] = small[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE].copy()
                            old[r * TILE:(r + 1) * TILE, c * TILE:(c + 1) * TILE] = tiles[int(i)]
                        q = 45 if len(ids) > 60 else 70
                        size = struct.pack(">HHBB", W, h, cols, rows); self.stats["frames"] += 1
                        if t - hello > 1:
                            hello = t; self._out(b"\x03" + size); self.touch()
                while tiles and budget > 0:
                    i = next(iter(tiles)); z = tiles.pop(i)
                    b = io.BytesIO(); Image.fromarray(z).save(b, "WEBP", quality=q, method=1); b = b.getvalue()
                    ver[i] = ver[i] % 255 + 1
                    parts = [b[k:k + PART] for k in range(0, len(b), PART)]
                    wait[i] = [ver[i], parts, time.time()]
                    for k, p in enumerate(parts):
                        budget -= self._out(struct.pack(">BHBBB", 1, i, ver[i], k, len(parts)) + p)
                acks = self.acks
                for i in list(wait):
                    v, parts, at = wait[i]
                    if i < len(acks) and acks[i] == v:
                        del wait[i]
                    elif time.time() - at > .7 and budget > 0:   # it got lost on the way
                        wait[i][2] = time.time()
                        for k, p in enumerate(parts):
                            budget -= self._out(struct.pack(">BHBBB", 1, i, v, k, len(parts)) + p)
                time.sleep(max(.005, .04 - (time.time() - t)))
        except Exception as e:
            _log("failed: " + repr(e)[:200])
        finally:
            for _ in range(3):
                self._out(b"\x05"); time.sleep(.03)
            self.over.set(); self.s.close(); self.close()
            if NOW[0] is self:
                NOW[0] = None
            _log(f"ended, {self.stats['bytes'] // 1024} KB sent, {self.stats['frames']} looks, speed {int(self.rate) // 1000} KB/s")


def answer(text):
    if NOW[0]:
        NOW[0].answer(text)


def show(on, say, what="screen"):
    import jarvis_call as CALL, jarvis_power as POWER
    now = NOW[0]
    if not on:
        if now:
            now.over.set()
        say(f"Okay. I stopped showing the {now.what}." if now else f"The {what} is not being shown."); return "live: off"
    if POWER._guest():
        say(f"Sorry, only my owner can see this {what}."); return "live: guest"
    if not CALL.live():
        say(f"Call me from your phone first. Then say show my {what}."); return "live: no call"
    if now and now.ready.is_set() and not now.over.is_set():
        if now.what == what:
            say(f"Your phone is already showing the {what}."); return "live: already"
        now.over.set(); time.sleep(.5)                           # from the screen to the camera, or back
    cam = None
    if what == "camera":
        cam = Camera()
        if not cam.ok:
            cam.close()
            say("I can't open the camera. Another program, or hand mode, may be using it."); return "live: no camera"
    cid = CALL.CALL["id"]

    def touch():
        CALL.CALL["at"] = time.time(); CALL._awake()
    live = NOW[0] = Live(lambda d: CALL._send(k="live", c=cid, text=json.dumps(d)), lambda: CALL.live() and CALL.CALL["id"] == cid, touch=touch)
    if cam:
        live.w, live.limit, live.gap, live.what, live.close, live.grab = 640, 14, .1, "camera", cam.close, cam.grab
    if not live.connect():
        live.over.set(); NOW[0] = None; live.close()
        CALL._send(k="live", c=cid, text='{"off":1}')
        say("I could not connect the picture to your phone. The two networks do not let us through. Wi-Fi or another network may help."); return "live: no connection"
    threading.Thread(target=live.run, daemon=True, name="JARVIS-Live").start()
    b = (getattr(POWER._main(), "_BRIDGE", None) or [None])[0]
    if b:
        b.update_state(message=f"Your phone is showing this {what} live.", status="SYSTEM ACTIVE // LIVE SCREEN")
    say(f"Here is your {what}."); return "live: on " + what
