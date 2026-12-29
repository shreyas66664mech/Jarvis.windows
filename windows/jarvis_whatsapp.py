"""TALK_PATCH: WhatsApp on this laptop: finds its real buttons (never pictures of chats) and makes a voice call."""
import ctypes, os, re, subprocess, sys, time
from ctypes import wintypes as W
from pathlib import Path

import jarvis_agent as A

u = ctypes.WinDLL("user32", use_last_error=True)
u.SendMessageTimeoutW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM, W.UINT, W.UINT, ctypes.c_void_p]
_CB = ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)


def _cls(h):
    b = ctypes.create_unicode_buffer(99); u.GetClassNameW(W.HWND(h), b, 99); return b.value


def _title(h):
    b = ctypes.create_unicode_buffer(200); u.GetWindowTextW(W.HWND(h), b, 200); return b.value


def pid(h):
    p = W.DWORD(); u.GetWindowThreadProcessId(W.HWND(h), ctypes.byref(p)); return p.value


def tops():
    out = []
    cb = _CB(lambda h, l: (out.append(h), True)[1]); u.EnumWindows(cb, 0); return out


def kids(h):
    out = []
    cb = _CB(lambda x, l: (out.append(x), True)[1]); u.EnumChildWindows(W.HWND(h), cb, 0); return out


def shell():
    """WhatsApp's own windows (the main one, and a call window when there is one)"""
    return [h for h in tops() if u.IsWindowVisible(W.HWND(h)) and _title(h) and A.SCREEN._exe(h) == "whatsapp.root.exe"]


def pages():
    """the web pages inside WhatsApp's windows: here the buttons are"""
    out = []
    for h in tops():
        if A.SCREEN._exe(h) == "msedgewebview2.exe" and "whatsapp" in _title(h).lower():
            out += [k for k in kids(h) if _cls(k) == "Chrome_RenderWidgetHostHWND"] or [h]
    return out


class App:
    def __init__(self):
        self.eyes = A.Eyes()

    def close(self):
        self.eyes.close()

    def open(self, address="whatsapp:", wait=12):
        subprocess.Popen(["explorer.exe", address])
        end = time.time() + wait
        while time.time() < end:
            for h in shell():
                if u.IsIconic(W.HWND(h)):
                    u.ShowWindow(W.HWND(h), 9)
            if shell() and len(self.look()) > 8:
                return True
            time.sleep(.5)
        return False

    def look(self):
        p, r = pages() + shell(), ctypes.c_size_t()
        for h in p:
            for o in (-4, 1, -25):                              # "somebody wants to read your buttons"
                u.SendMessageTimeoutW(W.HWND(h), 0x3D, 0, o, 2, 800, ctypes.byref(r))
        q = self.eyes.call(op="look", hwnds=p, timeout=12) if p else {}
        self.texts = q.get("texts", []) or []
        items = q.get("items", []) or []
        for x in items:                                         # LONG_V113: the list cuts a text at 300 letters
            if x["t"] == "Edit" and int(x.get("vl") or 0) > len(str(x.get("v") or "")):
                v = self.eyes.call(op="act", id=x["i"], how="value", timeout=8)
                if v.get("v"):
                    x["v"] = v["v"]
        return items

    def press(self, item):
        return self.eyes.call(op="act", id=item["i"], how="press", timeout=8)

    def named(self, name, press=False):
        return self.eyes.call(op="named", hwnds=pages(), name=name, press=press, timeout=12)

    def go(self, name, wait=4):
        """press a named button and wait a moment for the page"""
        end = time.time() + wait
        while time.time() < end:
            r = self.named(name, True)
            if r.get("ok"):
                time.sleep(.35); return True
            time.sleep(.15)
        return False

    def ready(self, name, wait=6):
        """WA_APP_PATCH: the text box whose name starts so, with WhatsApp in front and the cursor in it. None = not possible."""
        import jarvis_front
        end = time.time() + wait
        while time.time() < end:
            box = [x for x in self.look() if x["t"] == "Edit" and x["n"].startswith(name)]
            if len(box) == 1:
                if "whatsapp" not in A.SCREEN._exe(A.SCREEN.front_window()[0]) and shell():
                    jarvis_front.force_front(shell()[0]); time.sleep(.2)
                if self.eyes.call(op="act", id=box[0]["i"], how="focus", timeout=8).get("has") and "whatsapp" in A.SCREEN._exe(A.SCREEN.front_window()[0]):
                    return box[0]
            time.sleep(.3)
        return None

    # -------------------------------------------------- the microphone WhatsApp uses
    def mic(self, want=None):
        """Which microphone WhatsApp uses. With want: chooses it first. Returns the name shown afterwards."""
        self.go("^Chats$"); self.go("^You$")
        if not self.go("^Video & voice"):
            raise OSError("the voice settings of WhatsApp were not found")
        def now(other=""):
            end = time.time() + 4
            while time.time() < end:
                n = str(self.named(r"(Microphone Array|CABLE Output|Microphone \(|Headset|^Default - (?!Speakers|Headphones))").get("n") or "")
                if n and n != other:
                    return n
                time.sleep(.2)
            return ""
        name = self.before = now()
        if want and name and not re.search(want, name):
            self.go("^" + re.escape(name)); self.go(want); name = now(name)
        self.go("^Back$"); self.go("^Chats$")
        return name

    # -------------------------------------------------- the number
    def enter(self, num):
        """Types the number on WhatsApp's own number pad and checks it. Nothing is called yet."""
        num = "".join(c for c in str(num) if c.isdigit()); num = "91" + num if len(num) == 10 else num
        if not 11 <= len(num) <= 15:
            raise OSError("the number looks wrong")
        self.go("^Chats$"); self.go("^Calls$"); self.go("^Close$", .5)
        if not self.go("^Call a number$"):
            raise OSError("WhatsApp's number pad was not found")
        keys = {x["n"]: x for x in self.look() if x["t"] == "Button"}
        for c in "+" + num:
            self.press(keys[c])
        end = time.time() + 6
        while time.time() < end:
            it = self.look()
            typed = [re.sub(r"\D", "", x.get("v", "")) for x in it if x["t"] == "Edit" and not x["n"]]
            if num in typed and any(x["n"] == "Voice call" for x in it):
                return True
            time.sleep(.4)
        raise OSError("the number is not on WhatsApp, or was not typed right")

    def choose(self, name):
        """Picks one saved WhatsApp contact by its exact name in "New call". Two with the same name: stops."""
        key = ctypes.windll.user32.keybd_event
        self.go("^Chats$"); self.go("^Calls$"); self.go("^Close$", .5)
        if not self.go("^New call$"):
            raise OSError("WhatsApp's New call page was not found")
        if not self.ready("Search name"):
            raise OSError("the search box of WhatsApp could not be used")
        for v in [17, 65, -65, -17] + [w for c in name.upper() if c.isascii() and (c.isalnum() or c == " ") for w in (ord(c), -ord(c))]:
            key(abs(v), 0, 2 if v < 0 else 0, 0); time.sleep(.02)
        end, hit = time.time() + 6, []
        while time.time() < end and not hit:
            time.sleep(.5)
            hit = [x for x in self.look() if x["t"] == "Button" and x["n"].casefold().strip() == name.casefold().strip()]
        if len(hit) != 1:
            from jarvis_talk import NotReady
            raise NotReady(f"I found {len(hit) or 'no'} WhatsApp contacts with exactly that name")
        import jarvis_arrow
        if "whatsapp" not in A.SCREEN._exe(A.SCREEN.front_window()[0]):
            raise OSError("WhatsApp is not in front")
        jarvis_arrow.glide(hit[0]["x"], hit[0]["y"]); time.sleep(.3)
        now = [x for x in self.look() if x["n"] == hit[0]["n"] and x["t"] == "Button"]
        if len(now) != 1 or abs(now[0]["y"] - hit[0]["y"]) > 5:
            raise OSError("the list moved")
        jarvis_arrow.click(); time.sleep(1.2)
        picked = [m[1] for m in (re.fullmatch(r"Remove (.+) from add list", x["n"].strip()) for x in self.look()) if m]
        if [p.casefold() for p in picked] != [name.casefold().strip()]:
            raise OSError("not exactly this one contact was selected")

    def sound(self, want, stop=lambda: False, wait=12):
        """The microphone in the open call window (WhatsApp's settings page does not count for calls). True when it is chosen."""
        end, pressed, seen, gone = time.time() + wait, 0, False, 0
        hit = lambda x: re.search(r"^(Selected Device )?" + want, x["n"].strip())
        self.saw = []
        while time.time() < end and not stop():
            it = [x for x in self.look() if x["n"].strip()]
            self.saw = [x["n"].strip()[:30] for x in it if re.search(r"audio|micro|cable|call|ring|declin|busy|no answer|unavail", x["n"], re.I) and x["t"] != "DataItem"][:14]
            menu = [x for x in it if x["t"] == "MenuItem" and hit(x)]
            if not menu:
                b = [x for x in it if x["n"] == "Audio settings" and x["t"] == "Button"]
                seen, gone = seen or bool(b), 0 if b else gone + 1
                if seen and gone >= 6:                           # the call itself is over
                    return False
                if b and time.time() - pressed > 2.5:            # a second press too early closes the menu again
                    self.press(b[0]); pressed = time.time()
                time.sleep(.2); continue
            menu.sort(key=lambda x: x["y"])                      # the microphones stand above the speakers
            if menu[0]["n"].startswith("Selected"):
                b = [x for x in it if x["n"] == "Audio settings" and x["t"] == "Button"]
                if b:
                    self.press(b[0])                         # close the menu
                if "CABLE" not in want:
                    KEEP.unlink(missing_ok=True)
                return True
            if "CABLE" in want:
                KEEP.write_text("WhatsApp calls use the cable now")
            self.press(menu[0]); time.sleep(.6); pressed = 0
        return False

    def normal(self):
        """WhatsApp remembers the microphone of the last call. Puts the normal one back in the waiting room of an empty call; nobody is rung, nobody joins."""
        self.go("^Chats$"); self.go("^Calls$")
        if not self.go("^New call link$"):
            return False
        if self.go("^Video$", 6):
            self.go("^Voice$"); time.sleep(1)
        ok = self.go("^Join call$", 6) and self.sound("Default Communications")
        b = [x for x in self.look() if x["n"] == "Ignore" and x["t"] == "Button"]
        if b:
            self.press(b[0]); time.sleep(.6)
        self.go("^Close$", 1); self.go("^Chats$", 1)
        return bool(ok)

    def leave(self):
        self.go("^Back$", 1); self.go("^Close$", .5); self.go("^Chats$", 1)


END = re.compile(r"^(end|leave|hang up)$|\b(end|leave|hang up)\b.{0,12}\bcall\b", re.I)    # never "Cancel": that is on the contact page
KEEP = Path(__file__).resolve().parent / "whatsapp_mic.txt"                                        # what to put back if JARVIS is closed in the middle of a call


class Line:
    """One WhatsApp voice call."""
    def __init__(self, num, call=True):
        import sounddevice as sd, threading
        from jarvis_talk import NotReady, _log
        self.rang = False
        self.log, self.gone, self.talking, self.seen, self.out = _log, False, False, "", None
        dev = [i for i, d in enumerate(sd.query_devices()) if d["name"].startswith("CABLE Input") and d["max_output_channels"] and "WASAPI" in sd.query_hostapis(d["hostapi"])["name"]]
        if not dev:
            raise NotReady("the sound cable is missing")
        self.app = App(); self.hung = threading.Event()
        try:
            if not self.app.open() or not self.app.named("^Calls$").get("ok"):
                raise NotReady("WhatsApp on the laptop is not signed in or did not open")
            if self._end():
                raise NotReady("WhatsApp is already in a call")
            self.pid = None                                      # listen to the speakers
            by_name = not any(c.isdigit() for c in str(num))
            if not by_name:
                self.app.enter(num)
            self.out = sd.RawOutputStream(device=dev[0], samplerate=48000, channels=2, dtype="int16", latency=.12); self.out.start()
            if call:
                voice = lambda: [x for x in self.app.look() if re.fullmatch("Voice" if by_name else "Voice call", x["n"].strip()) and x["t"] == "Button"]
                self.before, self.main = {x["n"] for x in self.app.look()} | set(self.app.texts), set(shell())
                if by_name:
                    self.app.choose(num)
                b = voice()
                if len(b) != 1:
                    self.log("buttons: " + str([x["n"][:30] for x in self.app.look() if x["t"] in ("Button", "CheckBox") and (x["n"] not in self.before or "call" in x["n"].lower())])[:600])
                    raise OSError("not sure which call button is right")
                self.app.press(b[0])
                self.called = True; self.log("the call button was pressed")
                if not self.app.sound("CABLE Output", self.hung.is_set, 20):
                    self.log("no sound cable; on the screen: " + str(self.app.saw))
                    if self._end():
                        raise OSError("WhatsApp did not take the sound cable, so the call was ended")
                    self.gone = True; return                    # cut by the other person before the sound was ready
                threading.Thread(target=self._watch, daemon=True, name="JARVIS-WhatsApp").start()
        except BaseException as e:
            e.called = getattr(self, "called", False)            # did their phone ring already?
            self.hang(); raise

    def _end(self):
        return next((x for x in self.app.look() if x["t"] == "Button" and END.search(x["n"].strip())), None)

    def _watch(self):
        """Reads the call window: ringing, talking (a running clock), over."""
        start, miss, quiet, waited, clock = time.time(), 0, 0, False, set()
        while not self.hung.is_set():
            try:
                it = self.app.look(); b = next((x for x in it if x["t"] == "Button" and END.search(x["n"].strip())), None)
                texts = [t for t in list(self.app.texts) + [x["n"] for x in it] if t not in self.before]
            except Exception:
                b, texts = None, []
            clock |= {t.strip() for t in texts if re.fullmatch(r"(\d+[:∶])?\d{1,2}[:∶]\d{2}", t.strip())} if b else set()
            state = "talking" if b and len(clock) > 1 else "ringing" if b else "none"          # the clock is running, not only shown
            wait = any(re.match(r"(calling|ringing|connecting)", t.strip(), re.I) for t in texts)
            waited = waited or wait
            quiet = quiet + 1 if b and waited and not wait else 0
            if quiet >= 6 and state == "ringing":               # "Calling..." is gone and the call is still there: picked up
                state = "talking"
            if state != self.seen:
                self.log("whatsapp call: " + state); self.seen = state
            self.talking = self.talking or state == "talking"
            self.rang = self.rang or any(re.match(r"ringing", t.strip(), re.I) for t in texts)
            miss = 0 if b else miss + 1
            if miss >= 4 and time.time() - start > 8:
                self.gone = True; return
            time.sleep(.3)

    def up(self):
        return self.talking and not self.gone

    def play(self, pcm24):
        import numpy as np
        self.out.write(np.repeat(np.frombuffer(pcm24, "<i2"), 4).tobytes())       # 24 -> 48 kHz, two channels

    def hang(self):
        if self.hung.is_set():
            return
        self.hung.set()
        try:
            b = self._end()
            if b:
                self.app.sound("Default Communications", wait=6)            # your own calls keep the normal microphone
                b = self._end() or b; self.app.press(b); time.sleep(1.5)
            for h in set(shell()) - getattr(self, "main", set(shell())):      # a call window that is still open
                u.PostMessageW(W.HWND(h), 0x10, 0, 0); self.log("the call window was closed")
            self.app.leave()
            if KEEP.exists():                                    # the call was over before it could be put back
                self.log("normal microphone back: " + str(self.app.normal()))
        except Exception as e:
            self.log("hang up: " + repr(e)[:120])
        finally:
            if self.out:
                self.out.stop(); self.out.close()
            self.app.close()


def write(to, text, find=None):
    """TEXT_AFTER_PATCH: one WhatsApp message to one person: a number, or the exact name of a WhatsApp contact. The caller holds BUSY. True = sent."""
    from urllib.parse import quote
    text, norm = " ".join(str(text).split()), lambda s: " ".join(str(s or "").split())
    while len(quote(text)) > 1700:
        text = text[:-20].rstrip() + "…"
    by_name = not any(c.isdigit() for c in str(to)) or bool(find)
    num = re.sub(r"\D", "", str(to)); num = "91" + num if len(num) == 10 else num
    if not by_name and not 11 <= len(num) <= 15:
        raise OSError("the number looks wrong")
    a = App()
    front = lambda: "whatsapp" in A.SCREEN._exe(A.SCREEN.front_window()[0])
    def chat(it):
        head = [x["n"].strip()[13:].strip() for x in it if x["t"] == "Button" and x["n"].strip().startswith("Contact info ")]
        box = [x for x in it if x["t"] == "Edit" and x["n"].startswith("Type a message to")]
        return (head[0], box[0]) if len(head) == 1 and len(box) == 1 else (None, None)
    try:
        if not a.open():
            raise OSError("WhatsApp did not open")
        a.go("^Chats$")
        for _ in range(4):
            if a.go("^New chat$", 1):
                break
            a.go("^Back$", 1)
        else:
            raise OSError("New chat was not found")
        time.sleep(.8)
        if by_name:
            if not a.ready("Search name"):
                raise OSError("the search box could not be used")
            A.type_text(find or to)
            same, end, hit = str(to).casefold().strip(), time.time() + 6, []
            while time.time() < end and not hit:
                time.sleep(.6)
                rows = [x for x in a.look() if x["t"] == "Button" and x["n"].casefold().strip().startswith(same)]
                hit = [x for x in rows if x["n"].casefold().strip() == same] or rows
            if len(hit) != 1:
                raise OSError(f"{len(hit) or 'no'} contacts with that name")
            import jarvis_arrow                                 # this list only listens to a real click
            jarvis_arrow.glide(hit[0]["x"], hit[0]["y"]); time.sleep(.2)
            now = [x for x in a.look() if x["t"] == "Button" and x["n"] == hit[0]["n"]]
            if len(now) != 1 or abs(now[0]["y"] - hit[0]["y"]) > 5 or not front():
                raise OSError("the list moved")
            jarvis_arrow.click(); end = time.time() + 6
            while time.time() < end:
                time.sleep(.4)
                head, box = chat(a.look())
                if head and head.casefold() == same:
                    break
            else:
                raise OSError("the right chat did not open")
            if norm(box.get("v")) not in ("", norm(box["n"])):
                raise OSError("there is an unfinished message in that chat")          # the owner's own draft: not touched
            if not a.ready("Type a message to"):
                raise OSError("the message box could not be used")
            A.type_text(text)
        else:
            a.go("^Back$", 1); end = time.time() + 5
            while time.time() < end and not any(x["t"] == "Edit" and x["n"].startswith("Search or start") for x in a.look()):
                time.sleep(.3)
            time.sleep(1); os.startfile(f"whatsapp://send?phone={num}&text={quote(text)}")
        end = time.time() + 15
        while time.time() < end:
            time.sleep(.5)
            it = a.look(); head, box = chat(it)
            send = [x for x in it if x["t"] == "Button" and x["n"].strip() == "Send"]
            if head and norm(box.get("v")) == text and len(send) == 1 and (not by_name or head.casefold() == same):
                a.press(send[0])
                for _ in range(10):
                    time.sleep(.4)
                    if norm((chat(a.look())[1] or {}).get("v")) != text:
                        break
                return True                                     # pressed once: never send it twice
        raise OSError("the message box was not ready")
    finally:
        a.close()


def to_me(text):
    """MISSED_PATCH: writes to the owner's own chat ("Message yourself"). Goes to nobody else: the chat must be the one marked (You). True = sent."""
    from urllib.parse import quote
    from jarvis_talk import BUSY
    text = " ".join(str(text).split())
    while len(quote(text)) > 1700:
        text = text[:-20].rstrip() + "…"
    norm, front = lambda s: " ".join(str(s or "").split()), u.GetForegroundWindow()
    hidden = not [h for h in shell() if not u.IsIconic(W.HWND(h))]
    with BUSY:                                                  # never in the middle of a WhatsApp call
        a = App()
        try:
            if not a.open():
                raise OSError("WhatsApp did not open")
            a.go("^Chats$")
            for _ in range(4):                                  # in a narrow window an open chat hides the list
                if a.go("^New chat$", 1):
                    break
                a.go("^Back$", 1)
            else:
                raise OSError("WhatsApp is not signed in, or New chat was not found")
            num, end = set(), time.time() + 6
            while time.time() < end and not num:
                time.sleep(.4)
                num = {re.sub(r"\D", "", x["n"].split("(You)")[0]) for x in a.look() if x["t"] == "Button" and re.search(r"\(You\)\s+Message yourself$", x["n"].strip())}
            a.go("^Back$", 1)
            if len(num) != 1 or not 10 <= len(next(iter(num))) <= 15:
                raise OSError("the owner's own chat was not found")
            num = num.pop()
            link, tried = f"whatsapp://send?phone={num}&text={quote(text)}", 1
            end = time.time() + 5
            while time.time() < end and not any(x["t"] == "Edit" and x["n"].startswith("Search or start") for x in a.look()):
                time.sleep(.3)
            time.sleep(1)                                       # while the page still changes, WhatsApp ignores the link
            cleared = False
            os.startfile(link); begin = time.time(); end = begin + 20
            while time.time() < end:
                time.sleep(.5)
                it = a.look()
                box = [x for x in it if x["t"] == "Edit" and norm(x.get("v")) == norm(text)]
                send = [x for x in it if x["t"] == "Button" and x["n"].strip() == "Send"]
                mine = [x for x in it if x["t"] == "Button" and x["n"].strip().startswith("Contact info") and x["n"].strip().endswith("(You)") and re.sub(r"\D", "", x["n"]) == num]
                old = [x for x in it if x["t"] == "Edit" and x["n"].startswith("Type a message to") and norm(x.get("v")).startswith("JARVIS: I called you") and norm(x.get("v")) != norm(text)]
                if mine and old and not cleared and a.ready("Type a message to", 3):      # LONG_V113: JARVIS's own note that was never sent
                    cleared = True; A.keys("ctrl+a"); time.sleep(.1); A.keys("backspace"); time.sleep(.6)
                    os.startfile(link); begin = time.time(); end = begin + 15; continue
                if not mine and tried == 1 and time.time() - begin > 7:      # never twice into an open chat: the text would be added again
                    tried = 2; os.startfile(link); continue
                if len(box) == 1 and len(send) == 1 and mine:
                    a.press(send[0])
                    for _ in range(10):
                        time.sleep(.4)
                        if not [x for x in a.look() if x["t"] == "Edit" and norm(x.get("v")) == norm(text)]:
                            return True
                    return True                                 # pressed once: never send it twice
            raise OSError("the message box was not ready")
        finally:
            a.close()
            if hidden:
                for h in shell():
                    u.ShowWindow(W.HWND(h), 6)
            elif front:
                u.SetForegroundWindow(W.HWND(front))


def repair():
    """JARVIS was closed in the middle of a call: give WhatsApp its normal microphone back."""
    if KEEP.exists():
        a = App()
        try:
            if a.open():
                a.normal()
        finally:
            a.close()


def sounds():
    """[(out or in, device name, program, process, active now)] for every program that plays or records"""
    import jarvis_power as P
    V, D, addr = ctypes.c_void_p, W.DWORD, ctypes.addressof
    rows = []
    with P._Audio() as a:
        en = a.free[0]
        for flow, way in ((0, "out"), (1, "in")):
            col = a.out(en, 3, (ctypes.c_int, flow), (D, 1)); n = ctypes.c_uint(); P._com(col, 3, (V, addr(n)))
            for i in range(n.value):
                dev = a.out(col, 4, (ctypes.c_uint, i)); a.dev = dev; name = "?"
                try:
                    class KEY(ctypes.Structure):
                        _fields_ = [("g", P._GUID), ("p", D)]

                    class VAR(ctypes.Structure):
                        _fields_ = [("vt", W.WORD), ("r", W.WORD * 3), ("s", ctypes.c_wchar_p), ("x", V)]
                    st = a.out(dev, 4, (D, 0)); k, v = KEY(P._GUID("a45c254e-df1c-4efd-8020-67d146a850e0"), 14), VAR()
                    P._com(st, 5, (V, addr(k)), (V, addr(v))); name = v.s or "?"
                    lst = a.out(a.activate("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), 5); m = ctypes.c_int(); P._com(lst, 3, (V, addr(m)))
                    for j in range(m.value):
                        s = a.out(lst, 4, (ctypes.c_int, j)); p = D(); act = ctypes.c_int()
                        P._com(a.ask(s, "bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), 14, (V, addr(p))); P._com(s, 3, (V, addr(act)))
                        if p.value:
                            rows.append((way, name, P._exe_of(p.value), p.value, act.value == 1))
                except OSError:
                    pass
    return rows
