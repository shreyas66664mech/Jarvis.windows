"""TALK_PATCH: JARVIS talks to another person on a call, for the owner: a real conversation, not a recording.
  Talk      the conversation itself (Gemini Live: hears and speaks). Sound goes in with hear(), comes out with frame()
  AppSound  hears ONE program only (WhatsApp), so JARVIS never hears himself
JARVIS always says that he is an AI assistant, gives only the owner's message, and brings the answer back."""
import asyncio, ctypes, json, re, sys, threading, time
from ctypes import wintypes
from pathlib import Path

MODELS = ("gemini-3.8-live", "gemini-3.1-flash-live-preview", "gemini-2.5-flash-native-audio-latest")
import jarvis_names as NAMES                         # NAMES_PATCH: the names are asked for each time, they can change


def _owner():
    return NAMES.real() or "the owner of this number"


LONGEST = 240                                   # seconds of talking

RULES = """You are JARVIS, the AI assistant of {owner}. You are on a live phone call with {who}, whom {owner} asked you to call.
Speak like a warm, polite person on the phone: one or two short sentences at a time, then listen.
1. Your very first words, all in one go: hello, I am JARVIS, the AI assistant of {owner}; {owner} told me to tell you this: then THE MESSAGE; then: would you like to say anything to {owner}? Turn the message round: "I'm coming late" becomes "{owner} is coming late". If the message is a question, ask it.
2. Then be silent and listen to the whole answer. Repeat it in a few words and say you will tell {owner} right now.
3. Say goodbye, and then use the tool end_call.
THE MESSAGE FROM {owner}: <<{message}>>
Start in {language}. If they speak another language (Kannada, Hindi, English...), go on in theirs.
Never pretend to be {owner} or a human. You know NOTHING more than the message: if they ask something else (when, where, why), say you don't know and will ask {owner}. Never guess.
Never give out phone numbers, addresses, passwords, codes or money matters, and never promise anything for {owner}. What they ask you to do, you only pass on as a message.
If it is a wrong person, a voicemail or a recording, use end_call at once. If they are busy, be brief and end."""


def _log(m):
    f = getattr(sys.modules.get("__main__"), "log_error", None)
    (f or print)("DIAG: talk: " + m)


class Talk:
    def __init__(self, key, who, message, language="English", rules=RULES, voice="Charon", owner=None):
        self.key, self.voice = key, voice
        self.rules = NAMES.say(rules).format(owner=owner or _owner(), who=who, message=message, language=language)
        self.out, self.lock = bytearray(), threading.Lock()     # 24 kHz, 16 bit, one channel
        self.lines, self.reply, self.how = [], "", ""
        self.ready, self.over = threading.Event(), threading.Event()
        self.loop = self.inq = None
        self.said_at = self.heard_at = 0

    def start(self):
        threading.Thread(target=lambda: asyncio.run(self._run()), daemon=True, name="JARVIS-Talk").start()
        return self.ready.wait(20) and not self.over.is_set()

    def hear(self, pcm16k):
        if self.inq and not self.over.is_set():
            self.loop.call_soon_threadsafe(self.inq.put_nowait, pcm16k)

    def begin(self):
        """The other person has picked up."""
        self.hear("(The call was just answered. Greet now.)")

    def frame(self, n):
        """The next n bytes to play; silence when JARVIS is not speaking."""
        with self.lock:
            b = bytes(self.out[:n]); del self.out[:n]
        if b:
            self.said_at = time.time()
        return b + bytes(n - len(b))

    def stop(self, how="stopped"):
        self.how = self.how or how
        self.over.set()

    async def _run(self):
        from google import genai
        from google.genai import types as T
        self.loop, self.inq = asyncio.get_running_loop(), asyncio.Queue()
        tool = T.Tool(function_declarations=[T.FunctionDeclaration(name="end_call", description="Hang up, after goodbye was said.", parameters=T.Schema(
            type="OBJECT", required=["result", "answer"], properties={
                "result": T.Schema(type="STRING", enum=["told", "wrong_person", "voicemail", "refused"]),
                "answer": T.Schema(type="STRING", description="In English: everything the other person said that the owner should know. Empty when they said nothing special. Never invent.")}))])
        cfg = T.LiveConnectConfig(response_modalities=["AUDIO"], system_instruction=self.rules, tools=[tool],
                                  input_audio_transcription=T.AudioTranscriptionConfig(), output_audio_transcription=T.AudioTranscriptionConfig(),
                                  speech_config=T.SpeechConfig(voice_config=T.VoiceConfig(prebuilt_voice_config=T.PrebuiltVoiceConfig(voice_name=self.voice))))
        client = genai.Client(api_key=self.key, http_options={"api_version": "v1beta"})
        for model in MODELS:
            try:
                async with client.aio.live.connect(model=model, config=cfg) as s:
                    _log("connected to " + model)
                    self.ready.set()
                    jobs = [asyncio.create_task(x) for x in (self._feed(s, T), self._take(s, T), self._watch())]
                    done, rest = await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
                    for j in rest:
                        j.cancel()
                    await asyncio.gather(*rest, return_exceptions=True)
                    for j in done:
                        if j.exception():
                            raise j.exception()
                break
            except Exception as e:
                _log(f"{model}: {type(e).__name__} {str(e).replace(self.key, '***')[:160]}")
                if self.ready.is_set():
                    self.how = self.how or "line lost"; break
        self.how = self.how or "no connection"
        self.over.set(); self.ready.set()

    async def _watch(self):
        end = time.time() + LONGEST
        while not self.over.is_set():
            if time.time() > end:
                self.how = "too long"; return
            await asyncio.sleep(.1)

    async def _feed(self, s, T):
        while True:
            x = await self.inq.get()
            if isinstance(x, str):
                await s.send_realtime_input(text=x)
            else:
                await s.send_realtime_input(audio=T.Blob(data=x, mime_type="audio/pcm;rate=16000"))

    def _note(self, who, text):
        if self.lines and self.lines[-1][0] == who:
            self.lines[-1][1] += text
        else:
            self.lines.append([who, text])

    async def _take(self, s, T):
        while True:
            async for m in s.receive():
                c = m.server_content
                if c:
                    if c.interrupted:                           # the other person started to speak: be quiet at once
                        with self.lock:
                            self.out.clear()
                    if c.input_transcription and c.input_transcription.text:
                        self._note("them", c.input_transcription.text); self.heard_at = time.time()
                    if c.output_transcription and c.output_transcription.text:
                        self._note("JARVIS", c.output_transcription.text)
                    for p in (c.model_turn.parts or []) if c.model_turn else []:
                        if p.inline_data and p.inline_data.data:
                            with self.lock:
                                self.out += p.inline_data.data
                for f in (m.tool_call.function_calls or []) if m.tool_call else []:
                    if f.name == "end_call":
                        self.how, self.reply = str(f.args.get("result") or "told"), str(f.args.get("answer") or "").strip()[:600]
                        end = time.time() + 15
                        while self.out and time.time() < end:       # let the goodbye finish
                            await asyncio.sleep(.1)
                        await asyncio.sleep(.6)
                        return


# ------------------------------------------------------------------ hearing one program
class _GUID(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    def __init__(self, s):
        super().__init__(); ctypes.oledll.ole32.CLSIDFromString("{" + s + "}", ctypes.byref(self))


class _FMT(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("tag", wintypes.WORD), ("ch", wintypes.WORD), ("rate", wintypes.DWORD), ("bps", wintypes.DWORD), ("align", wintypes.WORD), ("bits", wintypes.WORD), ("cb", wintypes.WORD)]


class _PROP(ctypes.Structure):                  # PROPVARIANT holding a blob
    _fields_ = [("vt", wintypes.WORD), ("r", wintypes.WORD * 3), ("size", wintypes.ULONG), ("p", ctypes.c_void_p)]


def _m(obj, i, *types):
    """method number i of a Windows object"""
    t = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    f = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(t[i])
    return lambda *a: f(obj, *a)


class AppSound:
    """What the program with this process number (and its children) plays, as 16 kHz speech, given to got(bytes).
    pid None: everything the normal speakers play."""
    def __init__(self, pid, got):
        self.pid, self.got, self.over, self.ok, self.error = pid, got, threading.Event(), threading.Event(), ""
        threading.Thread(target=self._run, daemon=True, name="JARVIS-AppSound").start()

    def stop(self):
        self.over.set()

    def _run(self):
        V, D, P = ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER
        try:
            ctypes.windll.ole32.CoInitializeEx(None, 0)
            ready = threading.Event()
            QI = ctypes.WINFUNCTYPE(ctypes.c_long, V, V, P(V)); RC = ctypes.WINFUNCTYPE(ctypes.c_ulong, V); DONE = ctypes.WINFUNCTYPE(ctypes.c_long, V, V)

            def qi(this, iid, out):
                out[0] = this; return 0
            self._keep = (QI(qi), RC(lambda t: 1), RC(lambda t: 1), DONE(lambda t, op: (ready.set(), 0)[1]))
            table = (V * 4)(*[ctypes.cast(f, V) for f in self._keep])
            handler = (V * 1)(ctypes.addressof(table))
            args = (D * 3)(1, self.pid or 0, 0)                       # one program with its children
            prop = _PROP(vt=65, size=12, p=ctypes.addressof(args))
            op, hr, unit, cap = V(), ctypes.c_long(), V(), V()
            act = ctypes.WinDLL("mmdevapi").ActivateAudioInterfaceAsync
            act.argtypes, act.restype = [wintypes.LPCWSTR, V, V, V, P(V)], ctypes.HRESULT
            iid = _GUID("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2")
            if self.pid is None:
                en, dev = V(), V()
                ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(_GUID("BCDE0395-E52F-467C-8E3D-C4579291692E")), None, 23, ctypes.byref(_GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")), ctypes.byref(en))
                _m(en, 4, ctypes.c_int, ctypes.c_int, P(V))(0, 2, ctypes.byref(dev))          # the speakers calls use
                _m(dev, 3, V, D, V, P(V))(ctypes.byref(iid), 23, None, ctypes.byref(unit))
            else:
                act("VAD\\Process_Loopback", ctypes.byref(iid), ctypes.byref(prop), ctypes.addressof(handler), ctypes.byref(op))
                if not ready.wait(5):
                    raise OSError("no answer from Windows sound")
                _m(op, 3, P(ctypes.c_long), P(V))(ctypes.byref(hr), ctypes.byref(unit))
            if hr.value:
                raise OSError("sound of the program: %08x" % (hr.value & 0xffffffff))
            f = _FMT(1, 1, 16000, 32000, 2, 16, 0)
            _m(unit, 3, ctypes.c_int, D, ctypes.c_longlong, ctypes.c_longlong, V, V)(0, 0x00020000 | 0x80000000 | 0x08000000, 2000000, 0, ctypes.byref(f), None)
            _m(unit, 14, V, P(V))(ctypes.byref(_GUID("C8ADBD64-E71E-48a0-A4DE-185C395CD317")), ctypes.byref(cap))
            _m(unit, 10)()
            size, get, free = _m(cap, 5, P(D)), _m(cap, 3, P(V), P(D), P(D), V, V), _m(cap, 4, D)
            self.ok.set()
            t0, sent, buf = time.time(), 0, bytearray()
            while not self.over.is_set():
                n = D(); size(ctypes.byref(n))
                while n.value:
                    data, k, flag = V(), D(), D()
                    get(ctypes.byref(data), ctypes.byref(k), ctypes.byref(flag), None, None)
                    buf += bytes(k.value * 2) if flag.value & 2 else ctypes.string_at(data, k.value * 2)
                    free(k.value); size(ctypes.byref(n))
                due = int((time.time() - t0) * 16000) * 2 - sent   # Windows sends nothing while the program is silent: fill with silence
                if due >= 1280:
                    part = bytes(buf[:due]); del buf[:due]
                    if len(buf) > 9600:
                        part += bytes(buf); sent += len(buf); buf.clear()
                    self.got(part + bytes(max(0, due - len(part)))); sent += due
                time.sleep(.02)
            _m(unit, 11)()
        except Exception as e:
            self.error = repr(e)[:160]; _log("app sound: " + self.error)
            self.ok.set()


def loud(b):
    import numpy as np
    x = np.frombuffer(b, "<i2").astype("float32")
    return float((x * x).mean() ** .5) if len(x) else 0.0


class Ear:
    """The other person. pid: from that program alone, and from the speakers when it stays silent while they play.
    pid None: from the speakers at once (WhatsApp calls: Windows gives nothing for the program itself)."""
    def __init__(self, pid, got):
        self.n = self.sent = 0
        self.got, self.on, self.use, self.top = got, False, "app", {"app": 0.0, "all": 0.0}
        self.a, self.b = AppSound(pid, lambda x: self._in("app", x)), AppSound(None, lambda x: self._in("all", x))
        self.a.ok.wait(6); self.b.ok.wait(6)
        self.error = self.a.error and self.b.error
        if self.a.error or pid is None:
            self.use = "all"

    def _in(self, way, x):
        self.top[way] = max(self.top[way], loud(x))
        self.n += way == "all" and loud(x) > 60
        if self.use == "app" and self.top["app"] < 20 and self.n > 12:            # about half a second of sound that only the speakers have
            self.use = "all"; _log("listening through the speakers")
        if self.on and way == self.use:
            self.sent += loud(x) > 150; self.got(x)

    def stop(self):
        self.a.stop(); self.b.stop(); _log("loudest: app %.0f, speakers %.0f, used %s, %d loud pieces heard" % (self.top["app"], self.top["all"], self.use, self.sent))


# ------------------------------------------------------------------ the order: "call mom and tell her I will be late"
FAMILY = ({"mother", "mom", "mum", "mummy", "mama", "amma", "ma"}, {"father", "dad", "daddy", "papa", "appa"})
BUSY, NOW = threading.Lock(), [None, None]           # NOW: the talk and the line of the running call
MISSED = [False]                                     # TEXT_AFTER_PATCH: the last call did not bring the message to that person


class NotReady(Exception):
    pass


def match(t):
    """(person, message) from a cleaned sentence, or None. The answer is always brought back, so "then call me back" is left out."""
    back = re.sub(r"(?:,? (?:and|then|after|and then|and after|after that|and after that|later))+ (?:please )?(?:(?:call|ring|phone)(?: back)? (?:to )?me(?: back)?|(?:tell|inform|let) me)"
                  r"(?: (?:again|back|later|know|and|then|tell|inform|me|what|he|she|they|said|says|told|tells|will say|the answer|the reply|about it|it))*$", "", t).strip()
    m = _words(back)
    if m:
        return m
    head = r"(?:please |can you |could you |will you |jarvis |i want you to |i need you to |now )*"
    go = head + r"(?:(?:call|phone|ring|dial)(?: up)?|(?:make|give|put|do|place) (?:a |one )?(?:phone |whatsapp |voice )?(?:call|ring))(?: on whatsapp)? (?:to |for )?"
    who = r"(?!me\b|my (?:phone|laptop)\b|back\b)(?:my )?([^\W\d][\w.']*(?: [\w.']+){0,2}?)"
    by = r"(?:by|on|in|over|through|with|via) (?:a |the )?(?:phone |whatsapp |voice )?call(?:ing)?"
    for r in (go + who + r"(?: on whatsapp)?(?: and| then| to)* (?:say|says|saying|tell|telling|told|inform|informing|ask|asking|convey|let)(?: to)?(?: (?:her|him|them))?(?: know)?(?: that)? (?!me\b)(.{3,})",
              go + who + r"(?: that)? ((?:i|i'm|im|i'll|we|we're|he|she|they) .{3,})",
              head + r"(?:say|tell|inform|ask)(?: to)? " + who + " " + by + r"(?: that)? (.{3,})",
              head + r"(?:say|tell|inform|ask)(?: to)? (?!me\b)(?:my )?([^\W\d][\w.']*(?: home| amma| appa)?)(?: that)? (.{3,}?),? " + by):
        m = re.fullmatch(r, back)
        if m and not re.search(r"\b(?:because|so|and|about|for|if|when|that|say|tell|me|you|now|again|back|phone|laptop|computer)\b", m[1]):
            return m[1], m[2]
    return None


def _words(t):
    """(person, message) from a cleaned sentence, or None. Freer wording comes here through jarvis_meaning.py."""
    head = r"(?:please |can you |could you |will you |jarvis |i want you to |i need you to |now )*"
    who = r"(?!me\b|my (?:phone|laptop)\b|back\b)(?:my )?([^\W\d][\w.']*(?: [\w.']+){0,2}?)"
    tail = (r"(?: on whatsapp)?(?:(?: and| then| to|,)+ (?:please )?(?:tell|say|inform|let|ask|explain|talk)(?: to)?(?: (?:her|him|them))?|,? (?:tell|inform|let|ask) (?:her|him|them))"
            r"(?: know)?(?: that)? (.{3,})")
    m = re.fullmatch(head + r"(?:call|phone|ring|dial)(?: up)? (?:to )?" + who + tail, t) or \
        re.fullmatch(head + r"(?:give|make) (?:a call to )?" + who + r"(?: a (?:phone )?(?:call|ring))?" + tail, t)
    if m and re.match(r"give|make", re.sub("^" + head, "", t)) and not re.search(r"\b(call|ring)\b", t[:m.end(1) + 14]):
        m = None                                                # "give Ravi the book and tell him ..." is no phone call
    return (m[1], m[2]) if m else None


ANSWERS = Path(__file__).resolve().parent / "call_answers.json"      # the last 20 answers, only on this pen drive


def _answers():
    try:
        return json.loads(ANSWERS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def keep(who, text):
    ANSWERS.write_text(json.dumps((_answers() + [{"who": who, "at": time.time(), "text": text}])[-20:], ensure_ascii=False, indent=1), encoding="utf-8")


def asked(t):
    """"what did Ravi say" -> the name; "" = the last call"""
    m = re.fullmatch(r"(?:please |can you |jarvis )*(?:(?:tell me |repeat )?(?:again )?what (?:did|was) (?:my )?([\w. ]{2,30}?) (?:say|said|tell|told|reply|replied|answer|answered)(?: (?:to )?you)?(?: again)?"
                     r"|(?:tell me |repeat |say )(?:again )?(?:the )?(?:answer|reply) (?:from|of) (?:my )?([\w. ]{2,30}?)(?: again)?)(?: (?:on|in) the call)?", t)
    who = (m[1] or m[2]).strip() if m else None
    return "" if who in ("he", "she", "they") else None if who in ("i", "you", "we", "it") else who


def tell(who, say):
    import jarvis_power as POWER
    if POWER._guest():
        say("Sorry, only my owner can ask that."); return "talk: guest"
    w = who.casefold(); names = next((g for g in FAMILY if w in g), {w})
    hit = [a for a in _answers() if not w or any(n in a["who"].casefold() for n in names)]
    if not hit:
        say(f"I have no answer from {who}." if w else "I have not called anyone for you yet."); return "talk: no answer kept"
    say(time.strftime("On %d %B at %I:%M %p: ", time.localtime(hit[-1]["at"])) + hit[-1]["text"]); return "talk: told again"


def stop_match(t):
    return bool(BUSY.locked() and re.fullmatch(r"(?:please )?(?:stop|end|cancel|cut|hang up|disconnect)(?: up)?(?: (?:the|that|this|your))?(?: (?:call|calling|talking))?(?: (?:with|to) (?:my )?[\w ]{2,20})?", t))


def stop(say):
    if NOW[0]:
        NOW[0].stop("stopped by the owner")
    say("Okay, I am ending the call."); return "talk: stopped"


def number(who):
    m = sys.modules.get("__main__")
    book = m.load_contacts() if hasattr(m, "load_contacts") else {}
    who = who.casefold().strip()
    for n in [who] + [x for group in FAMILY if who in group for x in sorted(group)]:
        if n in book:
            return n, book[n]
    return who, None


def dial(num):
    """Calls and gives a line with .pid (whose sound is the other person), .play(bytes at 24 kHz), .up() (picked up?), .hang()"""
    import jarvis_whatsapp
    return jarvis_whatsapp.Line(num)


def talk(who, message, line, key, language="English"):
    """The whole call on an open line. Returns what to tell the owner."""
    j = Talk(key, who, message, language)
    NOW[:] = j, line; MISSED[0] = False
    if not j.start():
        line.hang(); return f"I could not call {who}, because my voice line did not open."
    ear = Ear(line.pid, j.hear)                                  # from the start: the ringing already shows which way works
    try:
        end = time.time() + 45
        while not line.up():
            if j.over.is_set():
                return f"I stopped the call to {who}. Your message was not given."
            if time.time() > end or line.gone:
                MISSED[0] = True
                return f"I called {who}, but " + ("the call was ended before we could talk. Maybe they declined it, or are busy." if line.gone else "nobody picked up." + ("" if getattr(line, "rang", True) else " I did not see it ringing, so their phone may be off or have no internet.")) + " Your message was not given."
            time.sleep(.3)
        ear.on = True
        if ear.error:
            MISSED[0] = True
            return f"I called {who}, but I could not hear them, so I ended the call. Your message was not given."
        j.begin(); quiet, asked = time.time(), 0
        while not j.over.is_set() and not line.gone:
            line.play(j.frame(1920))                            # 40 ms; play() waits until there is room
            if time.time() - max(quiet, j.said_at, j.heard_at) > 9:
                quiet, asked = time.time(), asked + 1
                if asked > 3:
                    j.stop("silent"); break
                j.hear("(It has been quiet for a while. Ask shortly if they can hear you.)")
        end = time.time() + 3
        while line.gone and not j.over.is_set() and time.time() < end:      # the last words are still being understood
            time.sleep(.1)
        j.stop("hung up")
    finally:
        if ear:
            ear.stop()
        line.hang(); j.stop(); NOW[:] = None, None
    heard, spoke = [t for w, t in j.lines if w == "them"], any(w == "JARVIS" for w, t in j.lines)
    _log(f"with {who}: {j.how}, {len(j.lines)} turns")
    MISSED[0] = j.how in ("voicemail", "silent") or j.how == "hung up" and not heard       # picked up and cut at once counts too
    if j.how == "told":
        return f"I talked with {who} and gave your message. " + (f"The answer: {j.reply}" if j.reply else "There was no special answer.")
    if j.how in ("wrong_person", "voicemail"):
        return f"I called {who}, but it was " + ("the wrong person." if j.how == "wrong_person" else "a voicemail.") + " Your message was not given."
    if j.how == "silent":
        return f"I called {who} and gave your message, but I heard no answer. I am not sure they heard me."
    if not spoke:
        return f"I called {who}, but the call ended before I could give your message."
    if heard:
        return f"I gave {who} your message, but then the call was cut. I heard them say: " + " ... ".join(h.strip() for h in heard)[-250:]
    return f"I spoke to {who}, but the call was cut before I heard an answer, so I am not sure the message was understood."


def text_after(name, num, message, told):
    """TEXT_AFTER_PATCH: the call did not work, so the owner's message goes to the same person on WhatsApp. Returns what to tell the owner."""
    import jarvis_whatsapp
    msg = re.sub(r"^(?:to|that) ", "", " ".join(message.split()))
    try:
        ok = jarvis_whatsapp.write(num, f"This is {NAMES.bot()}, the AI assistant of {_owner()}. I called you just now. Message from {_owner()}: {msg[:1].upper() + msg[1:]}")
    except Exception as e:
        _log("text after the call: " + repr(e)[:160]); ok = False
    _log("text after the call: " + str(ok))
    told = told.replace(" Your message was not given.", "")
    return told + (" So I sent them your message on WhatsApp." if ok else " I also could not write to them on WhatsApp, so they do not have your message.")


def order(who, message, say, num=None):
    import jarvis_call as CALL, jarvis_power as POWER
    if POWER._guest():
        say("Sorry, only my owner can ask me to call someone."); return "talk: guest"
    name, num = (who, num) if num else number(who)
    num = num or name                                           # not in my contacts: the exact name in WhatsApp
    if BUSY.locked():
        say("I am already on a call for you."); return "talk: busy"
    say(f"Okay. I am calling {name} now. I will call you with the answer.")            # DIRECT_PATCH: the order is the yes

    def work():
        with BUSY:
            try:
                MISSED[0] = False
                text = talk(name, message, dial(num), sys.modules["__main__"].api_key())
                if MISSED[0]:
                    text = text_after(name, num, message, text)
            except NotReady as e:
                text = f"I did not call {name}. {e}."
            except Exception as e:
                _log("failed: " + repr(e)[:160]); text = f"Something went wrong while I was calling {name}. I am not sure your message was given."
                if getattr(e, "called", False):                 # it rang there, but I could not speak
                    text = text_after(name, num, message, f"I called {name}, but the sound did not work, so I ended the call.")
        keep(name, text)
        if not CALL.line() or not CALL.ring(text):
            say(text)
    threading.Thread(target=work, daemon=True, name="JARVIS-TalkCall").start()
    return "talk: calling " + name
