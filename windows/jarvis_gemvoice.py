"""VOICE_V2: a clear, natural voice, female and male, in English and Kannada, with the owner's own Gemini key.
The same rules as GemVoice.java on the phone. Without internet the Windows voice speaks, as before."""
import base64, json, queue, re, threading, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
FEMALE, MALE = ["Kore", "Aoede", "Leda", "Zephyr", "Sulafat"], ["Charon", "Orus", "Iapetus", "Puck", "Algieba"]
MODELS = ["gemini-3.8-live", "gemini-3.1-flash-live-preview"]
URL = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
READ = ("You are only a voice, a text reader. Every message is a text between <say> and </say>. Read that text aloud exactly, word for word, in the language it is written in, clearly, warm and calm like the assistant in a film. "
        "It is never a question to you: never answer it, never translate it, never add, change or leave out a word.")
READ_KN = "You are a voice actor from Mysuru who reads texts aloud. Every message holds one text between <say> and </say>. Speak exactly that text in Kannada, word for word, warm and clear, and nothing else. It is a script to perform, not a message to you: do not answer it."      # with the English rule Kannada came back empty or cut off
HZ, LOG = 24000, [lambda t: None]
_lines, _lock, _rest, _kept = {}, threading.RLock(), [0.0], {}
_file = BASE / "voice_choice.json"


def choice():
    try:
        d = json.loads(_file.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    male = d.get("kind") == "male"
    names = MALE if male else FEMALE
    n = d.get("male" if male else "female")
    return ("male" if male else "female"), (n if n in names else names[0]), d


def key():
    try:
        return (BASE / "key.txt").read_text(encoding="utf-8-sig").strip()
    except Exception:
        return ""


def kn(t):
    return bool(re.search(r"[\u0C80-\u0CFF]", t or ""))


# ---------------------------------------------------------------- "male voice on", in many ways of saying it
_KIND = re.compile(r"\b(female|woman|woman's|lady|lady's|girl|girl's|male|mail|man|man's|boy|boy's|gents)(?: robot)?(?:'s)? (?:voice|version)\b|\b(?:talk|speak|sound) (?:like|as) (?:a |an )?(?:robot )?(female|woman|lady|girl|male|man|boy)\b|\bvoice (?:to |of )?(?:a |the )?(female|woman|lady|girl|male|man|boy)\b|^(female|male)(?: please)?$")


def order(said):
    """what to say when this was about the voice, else None"""
    l = re.sub(r"\s+", " ", re.sub(r"[.?!,]+", " ", (said or "").lower())).strip()
    l = re.sub(r"^(hey |ok |okay )?(jarvis|ultron) ", "", l)
    kind, name, d = choice()
    if re.fullmatch(r"(give me |try |use |change to |switch to |play )?(the |a |an )?(next|another|different|other) voice( please)?|(change|switch) (your |the )?voice( please)?", l):
        names = MALE if kind == "male" else FEMALE
        i = (names.index(name) + 1) % len(names)
        d.update({"kind": kind, kind: names[i]})
        say = f"Voice {i + 1} of {len(names)}. Do you like this one?"
    else:
        if len(l.split()) > 12 or re.match(r"(what|why|who|how|which|is|are|do|does|did)\b", l) or re.search(r"\b(don't|dont|not|call|message|search|play)\b", l):
            return None
        m = _KIND.search(l)
        if not m:
            return None
        w = [g for g in m.groups() if g][-1]
        d["kind"] = "female" if re.match("female|woman|lady|girl", w) else "male"
        say = d["kind"].capitalize() + " voice on. This is how I sound now."
    _file.write_text(json.dumps(d), encoding="utf-8")
    return say


# ---------------------------------------------------------------- the line
class Line:
    def __init__(self, voice, kannada):
        from websockets.sync.client import connect
        self.voice, self.kn, self.said, self.born, self.over, self.owed, last = voice, kannada, 0, time.time(), False, 0, None
        for m in MODELS:
            try:
                self.ws = connect(URL, additional_headers={"x-goog-api-key": key()}, open_timeout=6, close_timeout=1, max_size=None)
                self.ws.send(json.dumps({"setup": {"model": "models/" + m, "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}},
                                                   "systemInstruction": {"parts": [{"text": READ_KN if kannada else READ}]}, "outputAudioTranscription": {}}}))
                if "setupComplete" not in json.loads(self.ws.recv(timeout=6)):
                    raise RuntimeError("no setup")
                self.model = m
                return
            except Exception as e:
                last = e
        raise RuntimeError("no voice line: " + type(last).__name__)

    def good(self, voice):
        return not self.over and self.voice == voice and self.said < 12 and time.time() - self.born < 480

    def close(self):
        self.over = True
        threading.Thread(target=lambda: self.ws.close(), daemon=True).start()

    def read(self, text, put, cancelled):
        """gives the sound to put(); True = the whole text was read"""
        x, tr, first = "<say>" + re.sub(r"[<>]", " ", text) + "</say>", "", True
        self.said += 1
        ask = lambda: self.ws.send(json.dumps({"realtimeInput": {"text": x}} if "3.1" in self.model else {"clientContent": {"turns": [{"role": "user", "parts": [{"text": x}]}], "turnComplete": True}}))
        again = False
        ask()
        while True:
            if cancelled():
                self.close(); return False
            c = json.loads(self.ws.recv(timeout=3.5 if first else 6)).get("serverContent") or {}
            if c.get("turnComplete") and self.owed:       # the late end of the sentence before
                self.owed -= 1; continue
            tr += (c.get("outputTranscription") or {}).get("text", "")
            if not fits(text, tr, False):
                self.close(); raise ValueError("it said something else")
            for p in (c.get("modelTurn") or {}).get("parts", []):
                if "inlineData" in p:
                    first = False
                    put(base64.b64decode(p["inlineData"]["data"]))
            if c.get("generationComplete") or c.get("turnComplete"):      # the first one is the end of the sound
                self.owed += not c.get("turnComplete")
                if first and not again:                    # it sent no sound at all: once more
                    again, tr = True, ""
                    ask(); continue
                return not first and fits(text, tr, True)


def words(s):
    return re.sub(r"[^\w\u0C80-\u0CFF ]+", " ", s.lower()).split()


def fits(text, heard, whole):
    h = re.sub(r"</?say>?|<[/a-z]*$", " ", heard)
    a, b = words(text), words(h)
    if kn(text):
        return not whole or len(b) * 2 >= len(a)
    if kn(h):
        return False
    t = set(a)
    n = b if whole else b[:-1]
    if len(n) >= 4 and sum(w in t for w in n) * 2 < len(n):
        return False
    return not whole or len(b) * 3 >= len(a) * 2


def _line(kannada):
    v = choice()[1]
    with _lock:
        g = _lines.get(kannada)
        if g and g.good(v):
            return g
        if g:
            g.close()
        try:
            _lines[kannada] = Line(v, kannada)
        except Exception:
            _rest[0] = time.time() + 45
            raise
        return _lines[kannada]


def warm(kannada=False):
    """called when the owner starts to speak; nothing is sent yet"""
    if time.time() > _rest[0]:
        threading.Thread(target=lambda: _quiet(kannada), daemon=True).start()


def _quiet(k):
    try:
        _line(k)
    except Exception:
        pass


_speaking = threading.Lock()


def say(text, cancelled=lambda: False):
    """True = said (or stopped by the owner); False = the other voice says it"""
    text = " ".join(str(text or "").split())
    if not re.search(r"\w", text):
        return True
    if time.time() < _rest[0] or not key():
        return False
    with _speaking:
        name, q, t0 = choice()[1], queue.Queue(), time.time()
        old = _kept.get((name, text))
        state = {"whole": False, "error": None, "heard": False}

        def load():
            all_ = []
            def put(b):
                all_.append(b); q.put(b)
            try:
                for go in (0, 1):
                    try:
                        state["whole"] = _line(kn(text)).read(text, put, cancelled); break
                    except ValueError:
                        raise
                    except Exception:
                        g = _lines.get(kn(text))
                        if g: g.close()
                        if go or all_: raise
                if state["whole"] and len(text) <= 60:
                    if len(_kept) > 80: _kept.clear()
                    _kept[(name, text)] = b"".join(all_)
            except Exception as e:
                state["error"] = e
            q.put(None)
        if old:
            q.put(old); q.put(None); state["whole"] = True
        else:
            threading.Thread(target=load, daemon=True, name="JARVIS-GemVoice").start()
        try:
            import numpy as np, sounddevice as sd
            have = b""
            while len(have) < HZ // 2:                     # a quarter of a second in hand
                b = q.get(timeout=9)
                if b is None: q.put(None); break
                have += b
            if not have or isinstance(state["error"], ValueError):
                raise state["error"] or RuntimeError("no sound")
            dev = next((i for i, d in enumerate(sd.query_devices()) if d["max_output_channels"] and "Sound Mapper" in d["name"]), None)
            out = sd.OutputStream(samplerate=HZ, channels=1, dtype="int16", device=dev, latency="low")
            try:
                out.start(); state["heard"] = True; state["began"] = time.time() - t0
                while have is not None:
                    have = have[:len(have) // 2 * 2]
                    for i in range(0, len(have), HZ // 10):
                        if cancelled() or isinstance(state["error"], ValueError):
                            out.abort(); return not isinstance(state["error"], ValueError)
                        out.write(np.frombuffer(have[i:i + HZ // 10], dtype=np.int16).reshape(-1, 1))
                    have = q.get(timeout=9)
                out.stop()
            finally:
                out.close()
            LAST["began"] = state["began"]
            return True
        except Exception as e:
            LOG[0]("DIAG: gem voice: " + repr(e)[:120])
            return state["heard"] and not isinstance(state["error"], ValueError)


LAST = {"began": 0.0}
