"""THREE_V113 (version 1.13):
  1 duo   - the laptop's JARVIS and the phone's JARVIS (whatever name it has there) really talk: each thinks with its own prompt on its own device
  2 guard - "Number Three": watches the laptop while the owner is away. Always visible (red eye on the screen, camera light on), pictures stay on this drive
  3 solve - a question on paper, held in front of the camera, is taught on the study board
The fixed sentences below are only the quick way; free wording comes through PROMPT and act()."""
import ctypes, json, re, subprocess, sys, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent
PICS = BASE / "guard"
KEEP = 10                                   # so many pictures are kept, older ones are deleted
ACTIONS = ("discuss", "guard", "solve")
PROMPT = """
discuss:
The owner wants you (the laptop) and the assistant on the PHONE (often called Ultron) to talk with each other, debate, argue or decide something together, or wants the council (you, the phone and Number Three as judge) to meet, discuss or judge a question.
target = the topic or question, complete, as a short English sentence; "" when no topic was said. reply = "".

guard:
Number Three, the guard: the owner goes away and wants this laptop watched or protected, or is back and wants that to end, or asks who came meanwhile.
target = on, off or who. NOT for locking or shutting down the laptop. reply = "".

solve:
A question, exercise, homework or sum on PAPER (or in a book) that is held in front of the camera shall be solved, taught or explained step by step.
target = what the owner asked. Only reading a text aloud or naming a thing is look. reply = "".
"""
VOICE_ONLY = "Number Three only listens to your voice. Say it aloud."


def _main():
    return sys.modules.get("__main__")


def _log(m):
    f = getattr(_main(), "log_error", None)
    if f:
        f("DIAG: three: " + m)


def _bridge():
    return (getattr(_main(), "_BRIDGE", None) or [None])[0]


def _say(text):
    f = getattr(_main(), "speak", None)
    (f or print)(text)


def _show(message, status="SYSTEM ACTIVE // LISTENING"):
    b = _bridge()
    if b:
        try:
            b.update_state(message=message, status=status)
        except Exception:
            pass


# ------------------------------------------------------------------ the quick way: fixed sentences
_PH = r"(?:(?:my |the )?(?:phone|mobile)(?:'s)?(?: jarvis| assistant)?|ultron)"
_TALK = r"(?:talk|speak|discuss|debate|argue|chat|fight|think|decide|have a (?:talk|debate|discussion|chat|conversation|fight))"


def plan(t):
    """t = clean lower-case words. (kind, value) or None"""
    m = re.fullmatch(rf"{_TALK}(?: (?:it|this))?(?: over)? (?:with|to|and|against) {_PH}(?: (?:about|on|over|whether|if|and decide|and tell me) (.+))?", t) \
        or re.fullmatch(rf"(?:you and {_PH}|both of you|you both|you two)(?: should| must| can)? {_TALK}(?: (?:together|with each other|to each other))?(?: (?:about|on|over|whether|if) (.+))?", t) \
        or re.fullmatch(rf"{_TALK} (?:together|with each other|to each other)(?: (?:about|on|over|whether|if) (.+))?", t)
    if m:
        return "duo", (m.group(1) or "").strip()
    m = re.fullmatch(r"(?:(?:please )?(?:call|ask|open|start|summon|gather|wake)(?: up)? )?(?:the |my )?council(?: meeting)?(?: (?:about|on|whether|if|to decide|to discuss|to judge) (.+))?", t) \
        or re.fullmatch(r"(?:let|ask) (?:number (?:three|3)|the judge) (?:to )?(?:decide|judge)(?: (?:about|on|whether|if) (.+))?", t)      # COUNCIL_V113
    if m:
        return "duo", (m.group(1) or "").strip()
    if re.fullmatch(r"(?:who|did (?:any ?one|any ?body|some ?one)) (?:came|come|was here|was there|touch(?:ed)? (?:my |the )?laptop)(?: (?:here|near (?:my |the )?laptop|to (?:my |the )?laptop))?(?: while i was (?:away|out|gone))?|show me who came", t):
        return "guard", "who"
    if re.fullmatch(r"(?:number (?:three|3) |guard(?: mode)? )(?:stop|off|sleep|go to sleep|stand down|i am back|i'm back)(?: now)?|stop (?:guarding|watching)(?: (?:my |the )?laptop)?|(?:turn |switch )(?:the )?guard(?: mode)? off|(?:turn |switch )off (?:the )?guard(?: mode)?|stop (?:the )?guard(?: mode)?", t):
        return "guard", "off"
    if re.fullmatch(r"(?:number (?:three|3)[, ]*)?(?:please )?(?:guard|protect|watch over|watch|look after) (?:my |the |this )?(?:laptop|computer|pc)(?: (?:while|until|till|for|because) .+| now)?|number (?:three|3)(?: (?:wake up|on|guard|come))?|(?:turn |switch )?(?:the )?guard(?: mode)? on|(?:turn |switch )on (?:the )?guard(?: mode)?|start (?:the )?guard(?: mode)?", t):
        return "guard", "on"
    if re.fullmatch(r"(?:solve|teach me|teach|explain|answer|do) (?:this|the|my)(?: (?:maths?|physics|chemistry|science|homework))* (?:question|problem|sum|homework|exercise|equation|paper|page)s?(?: (?:on|from|in|with|through) (?:the |my |this )?(?:paper|book|camera|notebook|page))?", t) and "screen" not in t:
        return "solve", t
    return None


def run(kind, value, say):
    return duo(value, say) if kind == "duo" else guard(value, say) if kind == "guard" else solve(value, say)


def act(action, target, message, heard, say):
    x = str(target or "").strip()
    if action == "discuss":
        return duo(x, say)
    if action == "guard":
        x = x.casefold()
        return guard(x if x in ("on", "off", "who") else "on", say)
    return solve(x or str(heard or ""), say)


# ------------------------------------------------------------------ 1. the two talk
ROUNDS = 2                                  # five short sentences, about half a minute
DUO = {"id": "", "on": False, "stop": threading.Event(), "got": {}, "cv": threading.Condition(), "name": ""}
RULE = ("This is spoken aloud in a live talk between two assistants of the same owner. Say ONE short sentence, at most 16 words, plain spoken words, no lists, no emoji, no stage directions, never your own name in front. "
        "Answer what the other one just said, add one new real reason or fact about the topic itself (a joke about the other device may only come on top of it), be honest and useful, with a little friendly humour and teasing. Never insult the owner or any group. Never invent a number, and never claim anything about the owner's life (exams, marks, health, plans, habits) that the topic does not say; say if instead. ")


def talking():
    return DUO["on"]


def from_phone(m):
    """k = duo: hello | text n | said n | gone"""
    if m.get("d") != DUO["id"] or not DUO["on"]:
        return
    with DUO["cv"]:
        DUO["got"][str(m.get("p"))] = m
        DUO["cv"].notify_all()


def _wait(part, secs):
    end = time.time() + secs
    with DUO["cv"]:
        while part not in DUO["got"] and "gone" not in DUO["got"] and not DUO["stop"].is_set():
            left = end - time.time()
            if left <= 0:
                return None
            DUO["cv"].wait(min(left, .5))
        return DUO["got"].get(part)


def _line(topic, past, last):
    import jarvis_names as NAMES, jarvis_router as R
    me = str(NAMES.bot() or "Jarvis").capitalize()
    other = DUO["name"] or "Ultron"
    sys_ = (f"You are {me}, the assistant on the LAPTOP: calm, polite, a bit proud, you have a big screen, a study board and a small dragon. You talk with {other}, the assistant on the owner's PHONE. " + RULE
            + ("This is the END. The teasing is over: weigh both sides fairly and give the owner ONE clear, useful answer that you both stand behind, in ONE sentence of at most 22 words. The first words must be exactly: We agree. " if last else "" if past else "You begin: greet the other one by name in two or three words and give your opinion. "))
    text = f"Topic: {topic}\nThe talk so far:\n" + ("\n".join(f"{a}: {b}" for a, b in past) or "(nothing yet)") + f"\n{me}:"
    from google.genai import types
    import jarvis_fast as F
    ask = F.once(getattr(R._main(), "CLIENT", None), types, [text], dict(system_instruction=sys_, temperature=.7, max_output_tokens=160))
    try:                                                    # two models race: the free service is sometimes very slow
        out = F.race(R.LOOK, ask)
    except Exception as e:
        _log("duo: asked again: " + repr(e)[:80]); out = F.race(R.LOOK, ask)
    out = R.clean(out)
    return re.sub(rf"^\s*{re.escape(me)}\s*:\s*", "", out).strip()


def _verdict(topic, past):
    """COUNCIL_V113: Number Three has listened and decides"""
    import jarvis_fast as F, jarvis_names as NAMES, jarvis_router as R
    from google.genai import types
    me, other = str(NAMES.bot() or "Jarvis").capitalize(), DUO["name"] or "Ultron"
    sys_ = (f"You are Number Three, the calm, wise judge. {me} (the laptop) and {other} (the phone) argued about their owner's question. Judge the reasons, not the jokes. "
            f"Say first in two to four words who is right ({me}, {other}, or both), then give the owner ONE clear answer that can be acted on, with the deciding reason. Speak to the owner as you. "
            "At most 28 words in two short sentences, plain spoken words, no lists, no emoji, no introduction. Never invent a number. If one of them claimed something about the owner that the question does not say, ignore that claim.")
    text = f"Question: {topic}\n" + "\n".join(f"{me if a == 'Laptop' else a}: {b}" for a, b in past) + f"\n\nAll that is known about the owner is this question: {topic}\nAnything else the two said about the owner (an exam, a job, a plan, a habit) is made up: do not repeat it and do not use it as a reason.\nNumber Three:"
    ask = F.once(getattr(R._main(), "CLIENT", None), types, [text], dict(system_instruction=sys_, temperature=.4, max_output_tokens=160))
    try:
        out = F.race(R.LOOK, ask)
    except Exception as e:
        _log("duo: asked again: " + repr(e)[:80]); out = F.race(R.LOOK, ask)
    return re.sub(r"^\s*number three\s*:\s*", "", R.clean(out), flags=re.I).strip()


COUNCIL = {"p": None}


def _council(**m):
    """the hologram screen (three_council.py); the talk never waits for it"""
    p = COUNCIL["p"]
    bar = getattr(_main(), "BAR", None)
    if bar and hasattr(bar, "away") and (m.get("topic") or m.get("close")):
        bar.away(p if m.get("topic") else None)
    try:
        if m.get("open"):
            exe = Path(sys.executable).with_name("pythonw.exe")
            COUNCIL["p"] = subprocess.Popen([str(exe if exe.exists() else sys.executable), "-B", str(BASE / "three_council.py")], stdin=subprocess.PIPE, text=True, cwd=str(BASE))
        elif p and p.poll() is None:
            p.stdin.write(json.dumps(m) + "\n"); p.stdin.flush()
            if m.get("close"):
                COUNCIL["p"] = None; p.stdin.close()
    except Exception as e:                                  # closed by the owner with Esc: the talk goes on without it
        COUNCIL["p"] = None; _log("council: " + repr(e)[:80])


def _report(topic, past, answer):
    """what the owner hears on the phone, and reads on WhatsApp when nobody picks up"""
    import jarvis_fast as F, jarvis_router as R
    plain = f"We finished our discussion about: {topic}. {answer}"
    try:
        from google.genai import types
        sys_ = ("You phone your owner after two assistants, Jarvis on the laptop and " + (DUO["name"] or "Ultron") + " on the phone, discussed something. Tell it in at most three short spoken sentences, 50 words: "
                "what the topic was, the best point of each side, and what Number Three, the judge, decided. Speak to the owner as you. Start with: We finished our discussion. No lists, no emoji, invent nothing.")
        text = f"Topic: {topic}\n" + "\n".join(f"{a}: {b}" for a, b in past) + f"\nNumber Three decided: {answer}"
        out = R.clean(F.race(R.LOOK, F.once(getattr(R._main(), "CLIENT", None), types, [text], dict(system_instruction=sys_, temperature=.3, max_output_tokens=250)))).strip()
        return out[:600] if len(out) > 30 else plain
    except Exception as e:
        _log("duo: report: " + repr(e)[:80]); return plain


def _length(text):
    """how long the laptop needs to say it, in seconds"""
    try:
        import jarvis_fast as F
        with F.VOICE.lock:
            if F.VOICE.ready():
                return max(1.1, len(F.VOICE.make(text)) / F.HZ)
    except Exception:
        pass
    return max(1.1, len(text) * .06)


def duo(topic, say):
    import jarvis_call as CALL, jarvis_power as POWER, jarvis_router as R
    if POWER._guest():
        say("Sorry, only my owner can ask for that."); return "duo: guest"
    if DUO["on"]:
        say("We are still talking."); return "duo: busy"
    if not CALL.line():
        say("Your phone is not connected with me yet."); return "duo: no phone"
    if not R.online():
        say("I'm offline. We need the internet to talk."); return "duo: offline"
    topic = topic or "Who is more useful for our owner: the laptop or the phone?"
    DUO.update(id=uuid.uuid4().hex, on=True, name="")
    DUO["got"].clear(); DUO["stop"].clear()
    if CALL.live():                                         # asked on the phone: that call ends now, or the phone is busy with it
        cid = CALL.CALL["id"]
        CALL.CALL.update(state="ended", at=time.time()); CALL._send(k="bye", c=cid, text="Okay. We will talk it over.")
    else:
        say("Okay. We will talk it over.")
    threading.Thread(target=_duo, args=(topic,), daemon=True, name="JARVIS-Duo").start()
    return "duo: " + topic[:60]


def _duo(topic):
    import jarvis_call as CALL
    m, did = _main(), DUO["id"]
    send = lambda p, **x: CALL._send(k="duo", d=did, p=p, **x)
    barge, news = getattr(m, "_BARGE", {}), ""
    _council(open=1)
    try:
        end = time.time() + 12
        while CALL.live() and time.time() < end:                # asked from the phone: that short call ends first
            time.sleep(.2)
        with ThreadPoolExecutor(2) as x:
            first = x.submit(_line, topic, [], False)
            hello = None
            for _ in range(3):
                x.submit(send, "hello", topic=topic)
                hello = _wait("hello", 9)
                if hello or DUO["stop"].is_set():
                    break
            if DUO["stop"].is_set():
                return
            if not hello:
                _log("duo: the phone does not answer"); _say("The free message line to your phone is used up for today. It works again tomorrow morning." if time.time() < CALL._FULL[0] else "The phone does not answer. Please check that it is on and has internet."); return
            DUO["name"] = str(hello.get("name") or "")[:20]
            bar = getattr(m, "BAR", None)
            if bar and not bar.is_open():
                bar.open_bar()
            past, line = [], first.result(20)
            import jarvis_names as NAMES
            _council(topic=topic[:1].upper() + topic[1:], names=[str(NAMES.bot() or "Jarvis"), DUO["name"] or "Phone", "Number Three"], phase="talk")
            for n in range(ROUNDS):
                past.append(("Laptop", line))
                x.submit(send, f"line{n}", n=n, text=line, topic=topic)      # the phone thinks while this is spoken
                _show(line); _council(who=0, text=line, secs=_length(line))
                early = threading.Timer(_length(line) - 1.0, send, args=(f"go{n}",), kwargs={"n": n}); early.daemon = True; early.start()      # the phone needs a second to begin
                _say(line)
                if DUO["stop"].is_set() or barge.get("pending"):
                    return
                r = _wait(f"text{n}", 25)      # the free service is sometimes slow
                if not r or not r.get("text"):
                    if not DUO["stop"].is_set():
                        _say("The phone went away. Let's talk again later.")
                    return
                past.append((DUO["name"] or "Phone", str(r["text"])[:400]))
                _show((DUO["name"] or "Phone") + ": " + str(r["text"])[:200])
                _council(who=1, text=str(r["text"]), secs=max(1.5, len(str(r["text"])) * .065))
                nxt = x.submit(_verdict, topic, list(past)) if n == ROUNDS - 1 else x.submit(_line, topic, list(past), False)
                _wait(f"said{n}", 6 + len(str(r["text"])) * .1)
                if DUO["stop"].is_set() or "gone" in DUO["got"]:
                    return
                line = nxt.result(20)
            report = x.submit(_report, topic, list(past), line)      # made while the answer is spoken
            _council(who=2, text=line, secs=_length(line) / .68, phase="verdict"); deep(line, "NUMBER THREE // VERDICT", DUO["stop"].is_set)
            DUO["stop"].wait(2.5)                                   # the verdict stays on the screen for a moment
            import jarvis_router as R
            R.LAST.update(answer=line, at=time.time())
            if not DUO["stop"].is_set():
                news = report.result(20)
            _log("duo: finished")
    except Exception as e:
        _log("duo: " + repr(e)[:160])
        if not DUO["stop"].is_set():
            _say("Sorry, our talk stopped. Please ask again.")
    finally:
        try:
            send("end")
        except Exception:
            pass
        DUO["on"] = False
        _council(close=1)
    if news:                                                    # the owner may be anywhere: phone, and write when nobody picks up (jarvis_call._mind)
        try:
            m.MEM.log_event("discuss " + topic, "discuss", topic, "", news, guest=False)      # for "what did you two discuss?"
        except Exception:
            pass
        time.sleep(3)                                           # the phone closes the talk first
        _log("duo: the owner is called: " + str(CALL.ring(news + CALL.NEXT)))


def stop_duo():
    if DUO["on"]:
        DUO["stop"].set()
        with DUO["cv"]:
            DUO["cv"].notify_all()
        return True
    return False


# ------------------------------------------------------------------ 2. Number Three
GRACE = 20
G = {"on": False, "state": "", "over": threading.Event(), "owner": threading.Event(), "eye": None, "seen": [], "test": None, "since": 0}


def guarding():
    return G["on"]


def deep(text, status="NUMBER THREE // GUARDING", over=None):
    """the voice of Number Three: JARVIS's own voice, lower and with a small echo"""
    import numpy as np
    f = getattr(_main(), "FAST", None)
    _show(text, status)
    try:
        v, hz = f.VOICE, f.HZ
        with v.lock:
            if not v.ready():
                raise RuntimeError("no voice")
            x = v.make(text).astype(np.float32)
        y = np.interp(np.arange(0, len(x), .68), np.arange(len(x)), x)
        d = int(hz * .07)
        z = np.concatenate([y, np.zeros(d, np.float32)])
        z[d:] += .4 * y
        z = np.clip(z * .8, -32767, 32767).astype(np.int16)
        st = {"done": threading.Event(), "began": 0.0, "error": None}
        threading.Thread(target=v._play, args=(z, over or (G["over"].is_set if G["state"] == "alarm" else (lambda: False)), st), daemon=True).start()
        if st["done"].wait(len(z) / hz + 4) and not st["error"]:
            return
    except Exception as e:
        _log("deep voice: " + repr(e)[:100])
    _say(text)


class _LASTINPUT(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


def _touched():
    """when somebody last used the keyboard, mouse or touchpad (tick count)"""
    i = _LASTINPUT(ctypes.sizeof(_LASTINPUT), 0)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i))
    return i.dwTime


def _eye(word):
    p = G["eye"]
    try:
        if word == "open" and (p is None or p.poll() is not None):
            exe = Path(sys.executable).with_name("pythonw.exe")
            G["eye"] = subprocess.Popen([str(exe if exe.exists() else sys.executable), "-B", str(BASE / "three_eye.py")], stdin=subprocess.PIPE, text=True, cwd=str(BASE))
        elif p and p.poll() is None:
            p.stdin.write(word + "\n"); p.stdin.flush()
            if word == "close":
                G["eye"] = None
    except Exception as e:
        _log("eye: " + repr(e)[:100])


def owner_here():
    """the main program heard the owner's own voice"""
    if G["on"] and G["state"] in ("watch", "ask", "alarm"):
        G["owner"].set()
        return True
    return False


def guard(what, say):
    import jarvis_call as CALL, jarvis_face as FACE, jarvis_power as POWER
    if POWER._guest():
        say("Sorry, only my owner can talk to Number Three."); return "guard: guest"
    if what in ("on", "off") and POWER._from_typing() and not CALL.RUN["remote"]:      # an order from the owner's phone was spoken
        say(VOICE_ONLY); return "guard: typed"
    if what == "who":
        return who(say)
    if what == "off":
        if not G["on"]:
            say("Number Three is asleep."); return "guard: was off"
        G["over"].set(); say("Okay. Number Three goes to sleep." + _news()); return "guard: off"
    if G["on"]:
        say("Number Three is already watching."); return "guard: already"
    hand = getattr(_main(), "HAND", None)
    if hand is not None and getattr(hand, "on", False):
        say("Please turn hand mode off first. Number Three needs the camera."); return "guard: hand mode"
    if (getattr(_main(), "OWNER", None) or {}).get("print") is None and not FACE.enrolled():
        say("I don't know my owner yet. Say: learn my voice."); return "guard: no owner"
    if not FACE.DET.exists():
        say("I can't find my eyes. The face model is missing."); return "guard: no model"
    G.update(on=True, state="start", seen=[])
    G["over"].clear(); G["owner"].clear()
    threading.Thread(target=_guard, args=(CALL.live(),), daemon=True, name="JARVIS-Three").start()
    if CALL.live():
        say("Number Three is awake and watches your laptop.")
    return "guard: on"


def _news():
    n = len(G["seen"])
    return "" if not n else f" {'One person' if n == 1 else str(n) + ' times somebody'} came. Say: who came." 


def who(say):
    if not G["seen"]:
        old = sorted(PICS.glob("seen_*.jpg")) if PICS.exists() else []
        if G["on"] and G["state"] == "start":
            say("I was only starting. I did not watch yet."); return "guard: not yet"
        if old and time.time() - old[-1].stat().st_mtime < 86400:           # JARVIS was started again meanwhile
            G["seen"].append((old[-1].stat().st_mtime, str(old[-1])))
        elif not G["since"]:
            say("I have not been guarding. Say: Number Three, guard my laptop."); return "guard: never"
        else:
            say("I saw nobody."); return "guard: nobody"
    t, f = G["seen"][-1]
    say(f"{'Somebody' if len(G['seen']) == 1 else str(len(G['seen'])) + ' times somebody'} came, the last time at {time.strftime('%I:%M %p', time.localtime(t)).lstrip('0')}." + (" Here is the picture." if f else ""))
    if f:
        import os
        try:
            os.startfile(f)
        except OSError:
            pass
    return "guard: who"


class Eyes:
    """the camera, a few pictures a second; a face is looked for only when something moved"""
    def __init__(self):
        import cv2, jarvis_face as FACE
        self.cv2, self.cap, self.last, self.n = cv2, None, None, 0
        self.busy = 0                                          # looks in a row with a big movement: a person from the side or in the dark has no face
        self.det = cv2.FaceDetectorYN.create(str(FACE.DET), "", (320, 240), 0.8, 0.3, 20)

    def open(self):
        if self.cap is None:
            c = self.cv2.VideoCapture(0, self.cv2.CAP_DSHOW)
            if not c.isOpened():
                c.release(); return False
            c.set(3, 640); c.set(4, 480); c.set(self.cv2.CAP_PROP_BUFFERSIZE, 1)
            for _ in range(5):
                c.read()
            self.cap = c
        return True

    def close(self):
        if self.cap is not None:
            self.cap.release(); self.cap = None

    def look(self):
        """(picture, face seen)"""
        f = G["test"]() if G["test"] else None
        if f is None:
            if not self.open():
                return None, False
            self.cap.grab()
            ok, f = self.cap.read()
            if not ok or f is None:
                self.close(); return None, False
        s = self.cv2.resize(f, (320, 240))
        g = self.cv2.GaussianBlur(self.cv2.cvtColor(s, self.cv2.COLOR_BGR2GRAY), (9, 9), 0)
        part = 1.0 if self.last is None else float((self.cv2.absdiff(g, self.last) > 18).mean())
        moved = part > .01
        self.busy = self.busy + 1 if part > .05 and self.last is not None else 0
        self.last, self.n = g, self.n + 1
        if not moved and self.n % 8:
            return f, False
        _, faces = self.det.detect(s)
        return f, faces is not None and any(q[2] >= 20 for q in faces)


def _picture(f):
    """kept only on this drive, only the last few"""
    try:
        import cv2
        PICS.mkdir(exist_ok=True)
        p = PICS / time.strftime("seen_%Y%m%d_%H%M%S.jpg")
        p.write_bytes(cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes())
        for old in sorted(PICS.glob("seen_*.jpg"))[:-KEEP]:
            old.unlink()
        return str(p)
    except Exception as e:
        _log("picture: " + repr(e)[:100]); return ""


def _is_owner(frames):
    import jarvis_face as FACE
    try:
        return FACE.enrolled() and FACE.score_frames(frames) >= FACE.MATCH
    except Exception as e:
        _log("face: " + repr(e)[:100]); return False


def _guard(from_call):
    import jarvis_call as CALL, jarvis_live as LIVE
    over, owner, eyes = G["over"], G["owner"], None
    K = ctypes.windll.kernel32
    try:
        _eye("open")
        if from_call:
            end = time.time() + 60
            while CALL.live() and time.time() < end and not over.wait(.5):
                pass
        else:
            deep(f"I am Number Three. You have {GRACE} seconds to go.")
        eyes = Eyes()
        if over.wait(1 if from_call else GRACE):
            return
        if eyes.look()[0] is None:
            deep("I can not open the camera. I will only feel the keyboard and the mouse.")
        away = t0 = time.time()                                 # it starts when nobody has been in front of the laptop for 2 seconds, but at the latest after 12
        while time.time() - away < 2 and time.time() - t0 < 12:
            if over.wait(.25):
                return
            if eyes.look()[1]:
                away = time.time()
        owner.clear(); G.update(state="watch", since=time.time()); _eye("watch"); _log("guard: watching" + (", somebody is still there" if time.time() - away < 2 else ""))
        touch, faces, frames, quiet = _touched(), 0, [], 0.0
        while not over.is_set():
            K.SetThreadExecutionState(0x80000003)               # neither the laptop nor the camera goes to sleep
            if owner.is_set():
                break
            now = LIVE.NOW[0]
            if CALL.live() or now and not now.over.is_set() and now.ready.is_set():      # the owner is on the phone, perhaps looking through the camera
                eyes.close(); touch, faces = _touched(), 0; quiet = time.time() + 90; over.wait(.5); continue
            f, face = eyes.look()
            faces = faces + 1 if face else max(0, faces - 1)
            if face:
                frames = (frames + [f])[-6:]
            t = _touched(); hands = t != touch; touch = t
            moves = getattr(eyes, "busy", 0) >= 5
            if time.time() < quiet or not (faces >= 3 or hands or moves):
                over.wait(.2 if faces or getattr(eyes, "busy", 0) else .3); continue
            why = "touch" if hands else "face" if faces >= 3 else "movement"
            _log("guard: somebody is here, " + why)
            if faces and _is_owner(frames):
                owner.set(); break
            if not _challenge(eyes, f, owner, over):
                break
            touch, faces, frames, quiet = _touched(), 0, [], time.time() + 60
            G["state"] = "watch"; _eye("watch")
        if owner.is_set() and not over.is_set():
            G["state"] = ""
            _say("Welcome back." + _news())
    except Exception as e:
        _log("guard: " + repr(e)[:200]); _say("Number Three had a problem and stopped watching.")
    finally:
        K.SetThreadExecutionState(0x80000000)
        if eyes:
            eyes.close()
        _eye("close")
        G.update(on=False, state=""); _log("guard: off")


def _challenge(eyes, f, owner, over):
    """False = it was the owner (or the guard was switched off)"""
    import jarvis_call as CALL, jarvis_live as LIVE
    G["state"] = "ask"; _eye("ask")
    best = f
    G["seen"].append((time.time(), ""))                     # noted at once; taken back when it was the owner
    deep("Who is there? If you are my owner, call me by my name and say: I am back.")      # its own voice must not wake it: the name stands on the screen
    end = time.time() + 12
    while time.time() < end:
        g, face = eyes.look()
        if face:
            best = g
            if _is_owner([g]):
                owner.set()
        if owner.is_set() or over.wait(.25):
            if owner.is_set():
                G["seen"].pop()
            return False
    G["state"] = "alarm"
    G["seen"][-1] = (G["seen"][-1][0], _picture(best) if best is not None else "")
    _eye("alarm")
    linked = CALL.line() is not None
    if linked:
        threading.Thread(target=CALL.ring, args=("Number Three here. Somebody is at your laptop right now. I am showing you the camera.",), daemon=True).start()
    deep("This laptop is guarded. " + ("I am calling my owner now." if linked else "I have seen you."))
    if not linked:
        return not (owner.is_set() or over.is_set())
    end = time.time() + 100
    while time.time() < end and not CALL.live() and CALL.CALL["state"] == "ringing":
        if owner.is_set() or over.wait(.5):
            CALL_over(CALL); return False
    if CALL.live():
        eyes.close(); time.sleep(.8)
        said = []
        _log("guard: " + str(LIVE.show(True, said.append, "camera")))
        if said and "Here is" not in said[0]:
            CALL._send(k="say", c=CALL.CALL["id"], text=said[0])
    return not over.is_set()


def CALL_over(CALL):
    """the owner came back while the phone still rang"""
    if CALL.CALL["state"] == "ringing":
        CALL.CALL.update(state="ended", at=time.time()); CALL._send(k="bye", c=CALL.CALL["id"], text="")


# ------------------------------------------------------------------ 3. a question on paper
def solve(q, say):
    import jarvis_power as POWER, jarvis_router as R
    m, b = _main(), _bridge()
    if POWER._guest():
        say("Sorry, only my owner can use the camera."); return "solve: guest"
    if G["on"]:
        say("Number Three is using the camera. Say: Number Three, stop."); return "solve: guard"
    if not R.online():
        say("I'm offline, and I need the internet to read pictures."); return "solve: offline"
    say("Hold the page in front of the camera. Three. Two. One.")
    pic = R.shoot(big=True)
    if not pic:
        say("I couldn't use the camera. If hand mode is on, turn it off first."); return "solve: no camera"
    say("Got it. Let me work it out.")
    b.study = True
    m.start_lesson(m.CLIENT, b, "The page in front of the camera. " + str(q or "")[:200] + " If the page can not be read, do not guess: say so and say how to hold it.", file=("image/jpeg", pic))
    return "solve: lesson"
