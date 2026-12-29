"""CALL_PATCH: JARVIS calls the owner's phone when a task is finished, and does what the owner says on that call.

  "download this and call me when it's finished"        "I'm going outside, research black holes for 5 minutes and call me when done"
  "call me when the download is finished"               "call me in 20 minutes"                "test call"
From the phone, at any time: "tell my laptop to open the report", "what is the weather on my laptop", "call my laptop".

How it travels: the phone app and this program share one secret key (phone_link.json, made by pair_phone.py over the USB cable).
Every message is locked with that key (AES-GCM) and goes through the free relay ntfy.sh, which only ever sees locked text.
A command from the phone counts only in a conversation whose secret number this laptop has just made (a call, or an answer to the phone's knock)."""
import base64, ctypes, hashlib, hmac, json, os, queue, re, sys, threading, time, uuid
from pathlib import Path

import jarvis_meaning as MEANING
import jarvis_power as POWER

BASE = Path(__file__).resolve().parent
LINK = BASE / "phone_link.json"
RELAY = "https://ntfy.sh/"
SPARE, _FULL = "https://ntfy.adminforge.de/", [0.0]      # allowed by the owner on 29 Dec 2026; "" = no second relay
#              # TWO_LINES: the first gives 250 messages a day; until when it is full
PARTIAL = (".crdownload", ".part", ".opdownload", ".partial")
YES = re.compile(r"^(yes|yeah|yep|ok|okay|sure|do it|go ahead|haan|houdu)\b")

CALL = {"id": "", "state": "", "text": "", "at": 0.0, "tries": 0}      # state: ringing answered declined missed ended
RUN = {"thread": 0, "said": [], "remote": False, "cid": "", "handed": False}                       # the job that runs now, on the main worker thread
_TODO, _SEEN, _LOCK = {}, [], threading.RLock()
_START = time.time()
_ANSWERS = queue.Queue()
_ASKING = threading.Event()
_BRIDGE = [None]


def _log(m):
    POWER._log("call: " + m)


# ------------------------------------------------------------------ the locked line to the phone
class Line:
    def __init__(self, key, relay=RELAY):
        self.key, self.relay = key, relay
        name = lambda way: "jv" + hmac.new(key, ("topic " + way).encode(), hashlib.sha256).hexdigest()[:40]
        self.topics = {"pc": name("pc"), "ph": name("ph")}
        self.on, self.mine, self.web = False, False, None

    def gone(self):
        """OWNERLINK_V1: another phone is the owner now, so this line is over"""
        return self.mine and _LINE[0] is not self

    def lock(self, way, data):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        iv = os.urandom(12)
        body = dict(data, m=uuid.uuid4().hex, t=int(time.time() * 1000))
        return base64.b64encode(iv + AESGCM(self.key).encrypt(iv, json.dumps(body).encode(), way.encode())).decode()

    def unlock(self, way, text):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        raw = base64.b64decode(text, validate=True)
        return json.loads(AESGCM(self.key).decrypt(raw[:12], raw[12:], way.encode()))

    def send(self, way, data):
        import requests
        if self.web is None:
            self.web = requests.Session()                      # FAST_V1: one open connection for all messages: each answer arrives sooner
        body = self.lock(way, data)                            # made once: when a message arrives twice, the other side knows it already
        for n, wait in enumerate((0, 0.2, 2, 5)):
            time.sleep(wait)
            two = bool(SPARE) and self.relay == RELAY and (time.time() < _FULL[0] or n % 2)        # TWO_LINES
            try:
                r = self.web.post((SPARE if two else self.relay) + self.topics[way], data=body, timeout=10, headers=POWER.UA)
                if r.status_code == 200:
                    return True
                _log(f"relay says {r.status_code}")
                if r.status_code == 429 and not two:
                    _FULL[0] = time.time() + 3600
                    if not SPARE:
                        return False                            # trying again does not help today
            except requests.RequestException as e:
                _log("relay: " + type(e).__name__)
        return False

    def listen(self, way, got, stop=lambda: False, cap=60):
        """Calls got(message) for every real, new message, from both relays. Reconnects by itself."""
        if SPARE and self.relay == RELAY:
            threading.Thread(target=self._listen, args=(SPARE, way, got, stop, cap), daemon=True, name="JARVIS-Phone-2").start()
        self._listen(self.relay, way, got, stop, cap)

    def _listen(self, relay, way, got, stop, cap):
        import requests
        since, wait = str(int(time.time())), 2
        while not stop():
            try:
                with requests.get(relay + self.topics[way] + "/json", params={"since": since}, stream=True,
                                  timeout=(10, 100), headers=POWER.UA) as r:
                    if r.status_code != 200:
                        _log(f"the relay says {r.status_code}, trying again")
                    r.raise_for_status()
                    for line in r.iter_lines(chunk_size=1):
                        wait = 2
                        if stop():
                            return
                        try:
                            e = json.loads(line)
                        except ValueError:
                            continue
                        if e.get("event") != "message":
                            continue
                        since = e["id"]
                        try:
                            m = self.unlock(way, e.get("message", ""))
                        except Exception:
                            _log("a message with a wrong key was thrown away"); continue
                        with _LOCK:
                            if m["m"] in _SEEN or abs(time.time() * 1000 - m["t"]) > 180000:
                                continue
                            _SEEN.append(m["m"]); del _SEEN[:-500]
                        if stop():                              # OWNERLINK_V1: nothing more from a phone that is not the owner any more
                            return
                        try:
                            got(m)
                        except Exception as x:
                            _log("message failed: " + repr(x)[:200])
            except requests.RequestException:
                pass
            time.sleep(wait); wait = min(cap, wait * 2)


_LINE = [None]


def line():
    if _LINE[0] is None and LINK.exists():
        try:
            _LINE[0] = Line(base64.b64decode(json.loads(LINK.read_text(encoding="utf-8"))["key"]))
        except Exception as e:
            _log("phone_link.json is damaged: " + type(e).__name__)
    return _LINE[0]


def _send(**data):
    return bool(line() and line().send("pc", data))


def start(bridge):
    _BRIDGE[0] = bridge
    if (Path(__file__).resolve().parent / "whatsapp_mic.txt").exists():      # TALK_PATCH
        import jarvis_whatsapp
        threading.Thread(target=jarvis_whatsapp.repair, daemon=True).start()
    listen_now()


def listen_now():                                              # NAMES_PATCH: also called when a phone is connected while JARVIS runs
    ln = line()
    if ln and not ln.on:
        ln.on = ln.mine = True
        threading.Thread(target=ln.listen, args=("ph", _from_phone), kwargs={"stop": ln.gone}, daemon=True, name="JARVIS-Phone").start()


def _awake():
    ctypes.windll.kernel32.SetThreadExecutionState(1)          # "still working": Windows does not go to sleep (closing the lid still does)


# ------------------------------------------------------------------ calling
def live():
    return CALL["state"] == "answered" and time.time() - CALL["at"] < 600


HEARD = [0.0]                                                    # CHECK_1228: when the phone last said something


def lost():
    """a call that is still marked as going on, but the phone has been silent for a minute"""
    return live() and time.time() - max(HEARD[0], CALL.get("began", 0)) > 60 and not RUN["remote"]


def over_now():
    _log("the phone is gone, so the call is over")
    CALL.update(state="ended", at=0.0)


def ears_closed():
    """True during a call and 5 seconds after it: what the room hears then was said to the phone."""
    return live() or CALL["state"] == "ended" and time.time() - CALL["at"] < 5


NEXT = " What should I do next?"
RINGS, GAP, SILENT = 2, 6, 110          # MISSED_PATCH: two calls (the phone rings 45 s), a short pause, and how long to wait for a phone that says nothing


def ring(text):
    """Call the owner. During a call it is simply said on the call."""
    if live() and not lost():                                   # a lost call: ring again, the phone then just goes on
        return _send(k="say", c=CALL["id"], text=text)
    with _LOCK:
        if CALL.get("open"):                                    # it still rings for something else: one call tells both
            CALL["text"] = CALL["text"].replace(NEXT, "") + " " + text
            CALL["more"] = (CALL.get("more", "") + " " + text).strip()
            return True
        mine = uuid.uuid4().hex
        CALL.update(open=mine, tries=0)
    ok = _ring(text)
    threading.Thread(target=_mind, args=(CALL["id"], mine), daemon=True).start()
    return ok


def _ring(text):
    with _LOCK:
        CALL.update(id=uuid.uuid4().hex, state="ringing", text=text, at=time.time(), tries=CALL["tries"] + 1, more="")
    ok = _send(k="call", c=CALL["id"], text=text[-900:])
    _log(f"calling the phone, time {CALL['tries']}" if ok else "the phone could not be called (no internet?)")
    if not ok:
        CALL.update(state="missed", at=time.time())
    return ok


def _mind(cid, mine):
    """Keeps the laptop awake during the call. MISSED_PATCH: not picked up = one more call, then a WhatsApp message to the owner."""
    end, write, picked = time.time() + 1800, False, False
    try:
        while time.time() < end:
            _awake()
            with _LOCK:
                if CALL["id"] != cid:                           # the owner phoned the laptop in between: the news is still written
                    write = not picked; break
                text, state, past = CALL["text"], CALL["state"], time.time() - CALL["at"]
                if state == "ringing" and past > SILENT:        # phone off or without internet
                    CALL.update(state="missed", at=time.time()); _log("the phone said nothing"); continue
                if state == "answered" and not picked:
                    picked, CALL["open"] = True, False
                if state == "declined" or state == "missed" and CALL["tries"] >= RINGS:
                    write = True; break
                if state == "ended" or state == "answered" and not live():
                    break
                again = state == "missed" and past > GAP
            if again:
                _ring(text); cid = CALL["id"]
            time.sleep(1)
    finally:
        if CALL.get("open") == mine:
            CALL["open"] = False
    if write:
        tell(text)


def tell(text, waits=(0, 20, 60)):
    """MISSED_PATCH: the owner did not pick up, so write it into the owner's own WhatsApp chat."""
    import jarvis_whatsapp
    note = "JARVIS: I called you, but you did not pick up. " + text.replace(NEXT, "").strip() + ' When you are free, tell me "call my laptop".'
    for w in waits:
        time.sleep(w)
        try:
            if jarvis_whatsapp.to_me(note):
                _log("written to the owner on WhatsApp"); return True
        except Exception as e:
            _log("WhatsApp message: " + repr(e)[:160])
    _log("the WhatsApp message could not be sent"); return False


def _from_phone(m):
    HEARD[0] = time.time()
    if m.get("k") == "paired":                                 # NAMES_PATCH: the phone scanned the code
        import jarvis_connect
        jarvis_connect.paired(m); return
    if m.get("k") == "duo":                                    # THREE_V113: the phone's part of the talk
        import jarvis_three
        jarvis_three.from_phone(json.loads(m.get("text") or "{}")); return
    if m.get("k") in ("allow", "deny"):                        # OWNERLINK_V1: jarvis_gate hears these itself
        return
    if m.get("k") == "dial":                                   # PHONE_ORDERS_PATCH: the owner wants to talk to this laptop
        if m["t"] / 1000 < _START - 5:
            _log("a knock that is too old"); return
        if m.get("d") and m.get("d") == CALL.get("door") and live():   # WAKE_PATCH: the phone knocked again while it waited
            _send(k="up", d=str(m["d"])[:64], c=CALL["id"]); return
        if RUN["remote"]:
            _send(k="up", d=str(m.get("d"))[:64], busy=1); return
        with _LOCK:
            CALL.update(id=uuid.uuid4().hex, state="answered", text="", at=time.time(), tries=0, door=m.get("d"))
        _log("the phone knocked")
        _send(k="up", d=str(m.get("d"))[:64], c=CALL["id"])
        return
    if m.get("c") != CALL["id"] or not CALL["id"]:
        _log("ignored a message that belongs to no call"); return
    k = m.get("k")
    _log("phone: " + str(k))
    if k == "answer" and CALL["state"] in ("ringing", "missed", "declined"):
        CALL.update(state="answered", at=time.time(), tries=0)
        if CALL.get("more"):                                    # something else was finished while it rang
            t = threading.Timer(5, _send, kwargs=dict(k="say", c=CALL["id"], text=CALL["more"])); t.daemon = True; t.start(); CALL["more"] = ""
    elif k in ("declined", "missed") and CALL["state"] == "ringing":
        CALL.update(state=k, at=time.time())
    elif k == "ended":
        CALL.update(state="ended", at=time.time())
        _ANSWERS.put("no")
    elif k == "live":                                          # LIVE_PATCH: where the phone waits for the picture
        import jarvis_live
        jarvis_live.answer(str(m.get("text") or "{}"))
    elif k == "cmd" and m.get("to") and live():                # DIRECT_PATCH: "call mom and tell her ..." said to the phone
        import jarvis_talk
        cid = CALL["id"]
        CALL.update(state="ended", at=time.time())              # first: even a very quick result then rings the phone
        num, said = re.sub(r"\D", "", str(m.get("num") or ""))[:15], []
        if num and len(num) < 10:
            said.append("That phone number looks wrong.")
        else:
            jarvis_talk.order(str(m["to"])[:60], str(m.get("text") or "")[:400], said.append, num or None)
        _send(k="bye", c=cid, text=" ".join(said))
    elif k == "cmd" and live():
        CALL["at"] = time.time()
        text = str(m.get("text") or "")[:400].strip()
        named = bool(_LAPTOP.search(text))
        if not named and _is_stop(text):           # CALLSTOP_PATCH: the owner is done with the call, not with JARVIS
            _over(CALL["id"], "Goodbye."); return
        if not _ASKING.is_set():
            text = _here(text)
        if _ASKING.is_set():
            _ANSWERS.put(text)
        elif _secret(text):                                     # SHUT_PATCH: never keep, log or send a password
            _send(k="say", c=CALL["id"], text="Please don't tell me your password. I did not keep it, and I can't type it on the lock screen. What else should I do?")
        elif text:
            _queue(text, remote=True, trusted=False, named=named)


_LAPTOP = re.compile(r"(?i)\b(laptop|lap top|computer|pc|system)\b")


def _is_stop(text):
    f = getattr(POWER._main(), "is_stop", None)
    return bool(f and f(text))


def _over(cid, text):
    """CALLSTOP_PATCH: ends the call; JARVIS on the laptop stays, so the phone can call again"""
    _log("the owner ended the call by voice; JARVIS stays on")
    CALL.update(state="ended", at=time.time())
    _send(k="bye", c=cid, text=text)


def _secret(text):
    import jarvis_shut
    return jarvis_shut.secret(text)


def _here(text):
    """"open settings in laptop" -> "open settings": this IS the laptop"""
    t = re.sub(r"(?i)[ ,]+(?<!is )(?:on|in|from|at) (?:(?:my|the|this|your|our) )?(?:laptop|lap top|computer|pc|system)[ .!?]*$", "", text)
    t = re.sub(r"(?i)^(?:on|in) (?:(?:my|the|this|your|our) )?(?:laptop|lap top|computer|pc)[ ,]+", "", t)
    return t if len(t.split()) > 1 else text


def _queue(text, remote, trusted, named=True):
    key = uuid.uuid4().hex                     # a ticket only this program can make; typed text can't pretend to be one
    _TODO[key] = {"text": text, "remote": remote, "trusted": trusted, "cid": CALL["id"] if remote else "", "named": named}
    _BRIDGE[0]._commands.put("\x02" + key)


# ------------------------------------------------------------------ doing a task, and knowing when it is really finished
def _downloads():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return Path(os.path.expandvars(winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]))
    except OSError:
        return Path.home() / "Downloads"


def look():
    """{name: (size, time)} of the Downloads folder"""
    out = {}
    try:
        for f in os.scandir(_downloads()):
            if f.is_file():
                try:
                    s = f.stat(); out[f.name] = (s.st_size, s.st_mtime)
                except OSError:
                    pass
    except OSError:
        pass
    return out


def _is_part(n):
    return n.lower().endswith(PARTIAL)


def _size(n):
    return f"{n / 2 ** 30:.1f} gigabytes" if n >= 2 ** 30 else f"{max(1, round(n / 2 ** 20))} megabytes" if n >= 2 ** 20 else "a small file"


def watch(before, expect=False, start_wait=None, step=2.0, stuck=900):
    """Waits until downloads and research are really over. Returns (what happened, a sentence)."""
    begin = time.time()
    start_wait = start_wait if start_wait is not None else (90 if expect else 8)
    researched = seen = False
    calm, last, moved = 0, None, time.time()
    while True:
        _awake()
        now = look()
        parts = {n: v for n, v in now.items() if _is_part(n) and before.get(n) is None}
        new = {n: v for n, v in now.items() if not _is_part(n) and v[0] > 0 and before.get(n) != v and not n.lower().endswith((".tmp", ".ini"))}
        if POWER.JOB["on"]:
            researched = True
        if parts:
            seen = True
        if parts != last:
            last, moved = parts, time.time()
        if parts and time.time() - moved > stuck:
            return "stuck", "The download has stopped moving. It may need your help."
        if not parts and not POWER.JOB["on"]:
            if new or seen or researched:
                calm += 1
                if calm >= 3:
                    said = []
                    if new:
                        n = max(new, key=lambda x: new[x][1])
                        said.append(f"The download is finished: {Path(n).stem[:60]}, {_size(new[n][0])}." if len(new) == 1 else f"{len(new)} downloads are finished.")
                    elif seen:
                        said.append("The download was cancelled or it failed. There is no finished file.")
                    if researched:
                        said.append(f"The research about {POWER.JOB['topic']} is ready." if POWER.JOB["path"] else f"The research about {POWER.JOB['topic']} did not work.")
                    return ("done" if new or (researched and POWER.JOB["path"]) else "failed"), " ".join(said)
            elif time.time() - begin > start_wait:
                return ("failed", "The download did not start.") if expect else ("nothing", "")
        else:
            calm = 0
        time.sleep(step)


def run(payload, do):
    """The main loop gives every queued command to this. Normal ones just go on to `do`."""
    if not str(payload).startswith("\x02"):
        return do(payload)
    job = _TODO.pop(payload[1:], None)
    if not job:
        return
    text, remote = job["text"], job["remote"]
    before, wrong = look(), ""
    POWER.JOB["path"] = "" if not POWER.JOB["on"] else POWER.JOB["path"]
    RUN.update(thread=threading.get_ident(), said=[], remote=remote, cid=job["cid"], handed=False)
    pulse = threading.Event()
    if remote:
        threading.Thread(target=_pulse, args=(pulse, job["cid"]), daemon=True).start()
    try:
        do(("\x01" if job["trusted"] else "") + text)
    except KeyboardInterrupt:
        if remote and not job["named"]:                         # CALLSTOP_PATCH: understood as "stop", but nobody said the laptop
            _over(job["cid"], "Goodbye."); return
        if remote:
            _send(k="bye", c=job["cid"], text="JARVIS on the laptop is closing. Goodbye.")
        raise
    except Exception as e:
        _log("task failed: " + repr(e)[:200]); wrong = "Something went wrong with that task."
    finally:
        said = " ".join(RUN["said"])[:900]
        RUN.update(thread=0, remote=False, said=[])
        pulse.set()
    expect = bool(re.search(r"\bdownload", text)) and not re.search(r"open|show|folder|can't|cannot", text + " " + said)
    if remote:
        _send(k="say", c=job["cid"], text=wrong or said or "Done.")
        CALL["at"] = time.time()
    if RUN["handed"]:
        return                                                  # "... and call me when done": that task has its own watcher, one call is enough
    threading.Thread(target=_follow, args=(text, wrong or said, before, expect, remote), daemon=True).start()


def _pulse(stop, cid):
    while not stop.wait(25):
        CALL["at"] = time.time(); _awake()
        _send(k="busy", c=cid)


def _follow(text, said, before, expect, remote):
    how, result = watch(before, expect)
    _log(f"task over: {how}")
    if remote and how == "nothing":
        return                                                  # already answered on the call
    ring((result or f"I have finished: {text}. {said}").strip()[:700] + " What should I do next?")


def spoken(text):
    """From speak(): notes what JARVIS says during a task. True = the owner is on the phone, so don't say it to an empty room."""
    if RUN["thread"] != threading.get_ident():
        return False
    RUN["said"].append(str(text or "").strip())
    return RUN["remote"]


def ask_owner(question):
    """From ask_yes_no(): during a call the question goes to the phone. None = ask here as usual."""
    if RUN["thread"] != threading.get_ident() or not RUN["remote"]:
        return None
    while not _ANSWERS.empty():
        _ANSWERS.get_nowait()
    _ASKING.set()
    try:
        head = " ".join(RUN["said"]); RUN["said"].clear()
        if not live() or not _send(k="say", c=RUN["cid"], ask=1, text=(head + " " + question).strip()[:900]):
            return False
        t = _ANSWERS.get(timeout=75).casefold().strip(" .!?")
        return bool(YES.match(t)) and not re.search(r"\b(no|not|don't|dont|stop|wait)\b", t)
    except queue.Empty:
        return False                                            # no answer = no
    finally:
        _ASKING.clear()


# ------------------------------------------------------------------ understanding the sentence
_DONE = r"(?:done|finish\w*|complet\w*|over|ready|downloaded|ends?|ended)"
_ME = r"(?:(?:please|then|and|you|just|also|can you|could you) )*(?:call|phone|ring) me(?: back)?(?: on my phone)?"
_OUT = r"(?:i'm|im|i am|i will be|i'll be) (?:just )?(?:going|leaving|stepping|heading|out|outside|away)"


def match(text):
    """(kind, rest) or None. First the quick exact sentences, then the meaning (MEANING_PATCH)."""
    import jarvis_talk
    if jarvis_talk.match(POWER.clean(text)):
        return None                                             # TALK_PATCH: a call to somebody else, no need to ask Gemini
    got = _exact(text)
    if got and got[0] == "wait" and re.search(r"(?i)\b(?:finish\w*|complet\w*|done|after|once|when) (?:with )?(?:the )?[a-z]+ing [a-z]", text):
        got = MEANING.call(text) or got                         # "once you have finished downloading VLC, phone me": the work is in there
    return got or MEANING.call(text)


def _exact(text):
    """kind: task, wait, timer, test"""
    t = POWER.clean(text)
    if not t or len(t) > 300 or not re.search(r"\b(call|phone|ring|calling)\b", t):
        return None
    if re.fullmatch(r"(?:make a |do a |try a )?test call|call me now|call my phone(?: now)?|(?:try|test) calling me", t):
        return "test", ""
    m = re.fullmatch(r"(?:call|phone|ring) me (?:back )?(?:in|after) (\d{1,3}) (minutes?|hours?)(?: (?:and |to )*(?:tell me|remind me|say)?(?: to| that)? ?(.+))?", t)
    if m:
        mins = int(m.group(1)) * (60 if m.group(2).startswith("hour") else 1)
        return ("timer", (mins, m.group(3) or "")) if 0 < mins <= 720 else None
    if re.search(r"\b(?:tell|ask|send|message|text|whatsapp|inform) (?!me\b)(?:[a-z]+ ){1,4}?(?:to |that )?(?:please )?(?:call|phone|ring) me\b", t):
        return None                                             # "tell Rahul to call me": that is a message for Rahul
    m = re.search(rf"\b{_ME} (?:when|once|after|as soon as|if) .*\b{_DONE}\b.*$", t) or re.search(rf"\b(?:when|once|after|as soon as) (?:[a-z']+ ){{0,4}}?{_DONE}(?: [a-z]+){{0,2}}? {_ME}$", t)
    if not m:
        return None
    rest = t[:m.start()].strip()
    rest = re.sub(rf"^{_OUT}(?: (?:out|outside|away|home|to [a-z]+|for a while|for a walk|now))*(?: (?:so|and|please|now))*\b", "", rest).strip()
    rest = re.sub(rf"(?:\b(?:and|because|as|now|so) )*\b{_OUT}\b.*$", "", rest).strip()
    rest = re.sub(r"(?:^| )(?:and|then|please|so|now|jarvis|also|but)$", "", re.sub(r"(?: (?:and|then|please|so|now))+$", "", rest)).strip()
    return ("task", rest) if len(rest) > 3 else ("wait", "")


def wants(text):
    try:
        return match(text) is not None
    except Exception:
        return False


def handle(text, say):
    got = match(text)
    if not got:
        return None
    kind, rest = got
    if RUN["thread"] == threading.get_ident():
        RUN["handed"] = True
    if POWER._guest():
        say("Sorry, only my owner can ask me to call. Please say guest mode off first."); return "call: guest"
    if not line():
        say("Your phone is not linked with me yet."); return "call: not linked"
    if kind == "test":
        ok = ring("Hello. This is a test call from your laptop. What should I do next?")
        say("I am calling your phone." if ok else "I could not reach your phone. Please check the internet."); return "call: test"
    if kind == "timer":
        mins, what = rest
        t = threading.Timer(mins * 60, ring, args=[(f"You asked me to call you. {what}." if what else "You asked me to call you now.") + " What should I do next?"])
        t.daemon = True; t.start()
        say(f"Okay. I will call you in {mins} minutes."); return "call: timer"
    if kind == "task":
        say("Okay. I will call you when it is finished.")
        _queue(rest, remote=False, trusted=not POWER._from_typing()); return "call: task " + rest
    parts = {n: v for n, v in look().items() if _is_part(n) and time.time() - v[1] < 1800}
    if not parts and not POWER.JOB["on"]:
        say("I don't see a download or research running. Tell me the task, and then say call me when it is finished."); return "call: nothing running"
    before = {n: v for n, v in look().items() if n not in parts}
    threading.Thread(target=_follow, args=("the task", "", before, True, False), daemon=True).start()
    say("Okay. I will call you when it is finished."); return "call: waiting"
