"""NAMES_PATCH: what JARVIS calls the owner, what the owner calls JARVIS, and hearing that name.
names.json is private and stays on this drive. "Hey Jarvis" always works as well; it is the safe way back.
The wake model knows only "hey jarvis". Another name is heard by the offline Vosk model: it writes what a name SOUNDS like
("ultron" -> "all tron", "or throne"), so names are compared by their sound, not by their letters."""
import difflib, json, os, re, sys, threading, time
from collections import deque
from pathlib import Path

BASE = Path(__file__).resolve().parent
FILE = BASE / "names.json"
D = {"owner": "", "assistant": "JARVIS", "sounds": []}
_LOCK = threading.RLock()
_LOG = [lambda m: None]

# words that are said all day: as a name they would open JARVIS all the time
COMMON = set("""a about after again all alarm am an and any app are as ask at back be been before boy browser but by bye call camera can chrome close
come computer could day did do does done door down enough evening every everyone everything exam family father file files find food for friend from get girl give go going
good google guest had hand has have he hello help her here hey hi him his hold home house how i if in instagram is it just keep know laptop later leave let lets light listen
look lunch make man me message mode mom mother morning move much music my name need new next night no not nothing now of off office ok okay on once one open or our out
over people phone play please ready right room said say school see send she should show shut sir sit sleep slow so some something song start stop study system take talk
teacher tell thank thanks that the their them then there these they thing this time to today tomorrow tonight too try turn two up us use user very video voice wait want was water
way we weather web week well went were what whatsapp when where which while who why will window wish with work would yeah yes yesterday you your youtube
when finished run running drawn throne ultra""".split())
TITLES = {"boss", "sir", "madam", "maam", "ma'am", "master", "captain", "chief", "dude", "bro", "friend"}
VERBS = set("""open close play stop start what who when where why how is are can could tell show search find send call message turn switch set make read write take go hide exit quit shut
pause resume next remind remember explain give increase decrease volume mute unmute please copy paste undo restart lock download research study guest hand do will""".split())
LEAD = {"hey", "he", "hi", "hay", "a", "yeah", "ok", "okay", "hello", "hail", "hale", "hate"}


def _load():
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        D.update({k: d[k] for k in D if isinstance(d.get(k), type(D[k]))})
    except (OSError, ValueError):
        pass
    if not D["owner"]:
        try:
            D["owner"] = (BASE / "owner_name.txt").read_text(encoding="utf-8").strip()[:20]
        except OSError:
            pass
    D["assistant"] = D["assistant"] or "JARVIS"


def _save():
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(D, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, FILE)


def owner():
    return D["owner"] or "Boss"


def real():
    """the owner's own name for other people, or "" when only a title such as Boss is known"""
    return "" if owner().casefold() in TITLES else owner()


def bot():
    return D["assistant"]


def custom():
    return bot().casefold() != "jarvis"


def both():
    return {"owner": owner(), "assistant": bot(), "learning": LEARNING[0]}


def say(text):
    """JARVIS's own sentences with his name of today"""
    return re.sub(r"\bJARVIS\b|(?<=[Hh]ey )Jarvis\b(?! works)", lambda m: bot(), str(text)) if custom() and text else text


def shown(text):
    """what the owner said, for the screen"""
    return re.sub(r"^((?:hey |ok |okay |hi |hello )?)jarvis\b|\bjarvis$", lambda m: (m[1] or "") + bot(), str(text)) if custom() and text else text


def prompt_line():
    return f"Your name is {bot()}. The owner calls you {bot()} (written \"jarvis\" in some texts below). You call the owner {owner()}.\n"


def check(name, what):
    """(clean name, "") or ("", what is wrong)"""
    n = " ".join(str(name or "").split()).strip(" .,!?")
    if not re.fullmatch(r"[^\W_][\w' \u0900-\u0dff]{0,18}(?:[^\W_]|[\u0900-\u0dff])", n) or "_" in n:
        return "", "A name needs 2 to 20 letters or digits."
    words = n.casefold().split()
    if n == n.casefold():
        n = n.title() if n.isascii() else n
    if what == "assistant":
        if len(re.sub(r"[^a-z]", "", n.casefold())) < 3 or not n.isascii():
            return "", "My name needs at least 3 English letters, so I can hear it."
        if any(w in COMMON for w in words) or len(words) > 2 or n.casefold() in TITLES:
            return "", f"{n} is an everyday word. I would open all the time. Please choose another name."
    elif any(w in COMMON - {"sir", "boy", "man", "friend", "mother", "father"} for w in words):
        return "", f"{n} does not sound like a name."
    return n, ""


def change(owner_name=None, assistant=None):
    """(ok, what to say). Only the program calls this, after it checked that no guest is asking."""
    said = []
    with _LOCK:
        o, b = D["owner"], D["assistant"]
        if owner_name is not None:
            o, bad = check(owner_name, "owner")
            if bad:
                return False, bad
        if assistant is not None:
            if " ".join(str(assistant).split()).casefold() == bot().casefold():      # unchanged in the settings box
                assistant = bot()
            b, bad = check(assistant, "assistant")
            if bad:
                return False, bad
            b = "JARVIS" if b.casefold() == "jarvis" else b
        if o != owner():
            said.append(f"Okay, I will call you {o}.")
        new = b.casefold() != D["assistant"].casefold()
        if new or b != D["assistant"]:
            said.append(f"My name is {b} now. Say Hey {b}." + ("" if b == "JARVIS" else " Give me a minute to learn to hear it. Hey Jarvis works too."))
        D.update(owner=o, assistant=b)
        if new:
            D["sounds"] = []
        try:
            _save()
        except OSError as e:
            return False, "I could not save the name: " + type(e).__name__
    if new and custom():
        threading.Thread(target=learn, args=(b,), daemon=True).start()
    return True, " ".join(said) or "That is already so."


# ------------------------------------------------------------ what the owner asks (the clear ways; every other wording goes to the AI, see the prompt)
_NAME = r"([^\W_][\w']{1,19}(?: [^\W_][\w']{0,18})?)"
_GO = r"(?:(?:hey |ok |okay )?jarvis )?(?:please |now |so |and )*(?:from now on )?(?:please )?(?:you (?:can|should|must|may) )?"
_TAIL = r"(?: from now on| from today| now| please| instead| okay)*"
MY = re.compile(rf"(?i)^{_GO}(?:call me|address me as|(?:my name is|i am called)) {_NAME}{_TAIL}$")
YOUR = re.compile(rf"(?i)^{_GO}(?:your (?:new )?name (?:is|will be|shall be) (?:now )?|(?:i|we) (?:will|want to|would like to|shall|am going to)(?: now)? call you (?:as )?|change your name to |be ){_NAME}{_TAIL}$")
PHONE = re.compile(rf"(?i)^{_GO}(?:(?:connect|link|pair|join)(?: to| with)? (?:my|the|this|a) (?:new )?(?:phone|mobile)(?: (?:to|with) (?:my |the |this |your )?(?:laptop|computer|pc|you|jarvis))?|show (?:me )?(?:the |your )?(?:qr |connect(?:ion)? |phone |scan )?code(?: (?:to|for) (?:connect|scan|my phone).*)?){_TAIL}$")


def match(text):
    """("my_name" | "your_name" | "connect_phone", name) or None"""
    t = " ".join(re.sub(r"[^\w' ]", " ", str(text or "")).split())
    if PHONE.match(t):
        return "connect_phone", ""
    for action, rule, what in (("your_name", YOUR, "assistant"), ("my_name", MY, "owner")):
        m = rule.match(t)
        if m:
            name = re.sub(rf"(?i){_TAIL}$", "", m[1])
            if t.casefold().split()[0] == "be" and name.casefold() != "jarvis" or re.match(r"(?i)(the|an?|when|if|as|on|in|at|after|before|because|maybe|every|not|only|just|once|soon)\b", name):
                continue
            if re.search(r"(?i)\byour name is\b", t) and not re.search(r"(?i)\b(now|today)\b", t):
                continue                                        # "your name is nice": the AI decides
            n, bad = check(name, what)
            if n:
                return action, n
    return None


def about(text):
    """a sentence about a name: the offline words would write "Ultron" as "all tron", so the sound itself is sent to the AI"""
    t = str(text or "").casefold()
    return bool(re.search(r"\b(your|my|new|the|a|another) name\b|\bname (you|me|yourself)\b|\bcall(ing|ed)? (me|you)\b(?! (back|when|if|once|after|as soon|in|at|later|now|on|tomorrow)\b)|\baddress me\b|\brename\b", t))


# ------------------------------------------------------------ how a name sounds
def key(text):
    """the sound without the soft parts: ultron, all drawn, ultra on -> ALTRN"""
    t = re.sub(r"[^a-z]", "", str(text).casefold())
    first = "A" if t[:1] in "aeiouhy" else ""
    for a, b in (("tion", "sn"), ("sion", "sn"), ("sch", "s"), ("tch", "s"), ("ph", "f"), ("gh", ""), ("th", "t"), ("ch", "s"), ("sh", "s"), ("ck", "k"), ("wr", "r"), ("kn", "n"), ("x", "ks"), ("qu", "kf")):
        t = t.replace(a, b)
    t = re.sub(r"c(?=[eiy])", "s", t)
    t = t.translate(str.maketrans({"d": "t", "z": "s", "j": "s", "c": "k", "g": "k", "q": "k", "b": "p", "v": "f", "w": "f", "m": "n", **{c: " " for c in "aeiouhy"}}))
    return first + re.sub(r"(.)\1+", r"\1", t).replace(" ", "").upper()


def near(a, b):
    """the same sounds, or one soft consonant heard as another (l r n)"""
    return a == b or len(a) == len(b) >= 5 and [x for x in zip(a, b) if x[0] != x[1]] in ([p] for p in (("L", "R"), ("R", "L"), ("L", "N"), ("N", "L"), ("R", "N"), ("N", "R")))


_WORD = {"name": None, "known": False}


def _known(model):
    """does the Vosk model know every word of this name?"""
    n = bot().casefold()
    if _WORD["name"] != n and model is not None:
        _WORD.update(name=n, known=all(model.vosk_model_find_word(w) >= 0 for w in n.split()))
    return _WORD["known"] if _WORD["name"] == n else False


def _same(words):
    """how many of these first words are the name; 0 = none"""
    n = bot().casefold()
    k, known = key(n), _WORD["name"] == n and _WORD["known"]
    for i in range(min(3, len(words)), 0, -1):
        w = " ".join(words[:i])
        if w == n or w in D["sounds"]:
            return i
        if not known and len(k) >= 4 and near(key(w), k) and not (i == 1 and w in COMMON):
            return i
    return 0


def called(text):
    """"hey <name> ...": the number of words that are the call, else 0. Only at the start of what is said."""
    words = re.sub(r"[^a-z0-9' ]", " ", str(text or "").casefold()).split()
    if not custom() or len(words) < 1:
        return 0
    if words[0] in LEAD and len(words) > 1:
        n = _same(words[1:])
        if n:
            return n + 1
    if words[0][0] in "hy" and key(bot())[:1] == "A" and len(key(bot())) >= 4 and not _WORD["known"]:      # "hey ultron" -> "hail drawn"
        for i in (2, 3):
            if len(words) >= i and near(key(" ".join(words[:i])), key(bot())):
                return i
    return 0


ENDS = r"(stop|exit|quit|close|shut ?down|turn off|switch off|go|go back|come back|hide|bye|good ?bye|sleep|go to sleep|take rest|take a rest|thank you|thanks|hello|hi|hey|please)"


def norm(text):
    """The name of today, where JARVIS is spoken TO, becomes "jarvis": every older command then works with it.
    "play ultron songs" or "what is ultron" stay as they are."""
    t = str(text or "")
    if not custom() or not t.strip():
        return t
    n = re.escape(bot())
    t2 = re.sub(rf"(?i)^(\W*(?:(?:hey|hi|ok|okay|hello)\W+)?){n}(?=\W*$)", r"\1jarvis", t)
    t2 = re.sub(rf"(?i)^(\W*(?:hey|hi|ok|okay|hello)\W+){n}\b", r"\1jarvis", t2)
    t2 = re.sub(rf"(?i)^(\W*){n}(?=\W+(?:{'|'.join(VERBS)})\b)", r"\1jarvis", t2)
    t2 = re.sub(rf"(?i)^(\W*(?:(?:please|now|ok|okay)\W+)*{ENDS}(?:\W+the)?\W+){n}(?=\W*(?:completely|now|please)?\W*$)", r"\1jarvis", t2)
    if t2 == t:
        k = called(t)
        if k:
            t2 = " ".join(["hey jarvis"] + t.split()[k:])
    return t2


# ------------------------------------------------------------ hearing it
def _model():
    m = sys.modules.get("__main__")
    box = getattr(m, "LOCAL_STT", None)
    for _ in range(100):
        if box and box.get("model") is not None:
            return box["model"]
        if not box:
            break
        time.sleep(0.2)
    from vosk import Model, SetLogLevel
    SetLogLevel(-1)
    return Model(str(BASE / "models" / "vosk-model-small-en-in-0.4"))


LEARNING, DONE = [False], [lambda t: None]


def start(log, done):
    """when JARVIS starts: a name that was not learned to the end is learned now"""
    _LOG[0], DONE[0] = log, done
    if custom():
        import jarvis_wakename as W
        try:
            W.Model(bot())
        except Exception:
            threading.Thread(target=learn, args=(bot(),), daemon=True).start()


def learn(name):
    LEARNING[0] = True
    try:
        _learn(name)
    finally:
        LEARNING[0] = False


def _learn(name):
    """Teaches this computer the new name, from voices that say it into memory (about half a minute, never aloud):
    a small sound model (jarvis_wakename) and what the offline words sound like."""
    try:
        import jarvis_wakename as W
        from vosk import KaldiRecognizer
        sounds = W.windows_voices(name) + W.edge_voices(name)
        ok = bot() == name and W.learn(name, sounds=sounds)
        VERSION[0] += 1
        model, found, k = _model(), [], key(name)
        for d in sounds:
            if bot() != name:
                return
            rec = KaldiRecognizer(model, 16000)
            rec.AcceptWaveform(b"\0" * 16000 + d.tobytes() + b"\0" * 32000)
            words = json.loads(rec.FinalResult()).get("text", "").split()
            tail = " ".join(words[1:4]) if words and words[0] in LEAD else ""
            t = key(tail)
            if (tail and tail not in COMMON and tail not in found and not re.match(r"(i|you|he|she|we|they|it|don|do|let|all of|on|and|your|my)\b", tail)
                    and len(t) >= 3 and abs(len(t) - len(k)) <= 1 and t[:1] == k[:1] and t[-1:] == k[-1:]):
                found.append(tail)
        with _LOCK:
            if bot() == name:
                D["sounds"] = found[:16]
                _save()
        _LOG[0](f"DIAG: names: the new name is learned (sound model {ok}, {len(found)} ways to write it)")
        if bot() == name:
            DONE[0](f"I can hear my new name now. Say Hey {name}.")
    except Exception as e:
        _LOG[0]("DIAG: names: learning: " + repr(e)[:200])


VERSION = [0]


class Ear:
    """Beside the wake model, only while another name is set.
    A name the offline words know (Friday, Nova): the words decide, so "the exam is on Friday" does not open JARVIS.
    A name they do not know (Ultron): the sound model decides, or both together. The words are looked at only while somebody talks."""

    def __init__(self, model, wake=None):
        """model: the offline words, or a function that gives them (they load in the background); wake: the hey-jarvis model"""
        self.get = model if callable(model) and not hasattr(model, "vosk_model_find_word") else lambda: model
        self.model, self.wake, self.rec, self.quiet, self.count, self.frames = self.get(), wake, None, 0, 0, 0
        self.before, self.levels = deque(maxlen=6), deque(maxlen=60)
        self.used, self.sound, self.version, self.peak, self.why = 0.0, None, -1, deque(maxlen=20), ""
        _known(self.model)

    def _sound(self):
        """the sound model; it uses the numbers the wake model has just made, so it costs almost nothing"""
        if self.version != (VERSION[0], bot()):
            self.version, self.sound = (VERSION[0], bot()), None
            try:
                import jarvis_wakename as W
                self.sound = W.Model(bot())
            except Exception:
                pass
        if self.sound is None or self.wake is None:
            return False
        self.frames += 1
        if self.frames < 14:                                    # what was said before this listening began does not count
            return False
        steps = self.wake.preprocessor.feature_buffer[-10:]
        hit = len(steps) == 10 and self.sound.hear(steps)
        self.peak.append(self.sound.last)
        return hit

    def _both(self, text):
        """the sound is a little like the name, and the words are a little like it as well"""
        w = re.sub(r"[^a-z0-9 ]", " ", text.casefold()).split()
        if not w or self.sound is None or max(self.peak, default=-9) < self.sound.limit * 0.8:
            return False
        k = key(bot())
        rest = [w[1:1 + i] for i in (1, 2, 3)] if w[0] in LEAD else []
        rest += [w[:i] for i in (2, 3)] if w[0][0] in "hyo" else []
        return any(r and difflib.SequenceMatcher(None, key(" ".join(r)), k).ratio() >= 0.66 for r in rest)

    def hear(self, frame, level):
        """frame: int16 sound, level: how loud. True = "hey <name>" was said."""
        if not custom():
            return False
        t0 = time.perf_counter()
        try:
            return self._hear(frame, level)
        finally:
            self.used += time.perf_counter() - t0

    def _hear(self, frame, level):
        self.model = self.model or self.get()
        known = _known(self.model)
        if self._sound() and not known:
            self.rec, self.why = None, "sound"
            self.peak.clear()
            return True
        if self.model is None:
            return False
        self.before.append(frame.tobytes())
        base = sorted(self.levels)[len(self.levels) // 2] if self.levels else level
        loud = level > max(120.0, base * 2.2)
        self.levels.append(min(level, max(base, 60.0) * 1.5))
        if self.rec is None:
            if not loud:
                return False
            from vosk import KaldiRecognizer
            self.rec, self.quiet, self.count = KaldiRecognizer(self.model, 16000), 0, 0
            data = b"".join(self.before)
        else:
            data = self.before[-1]
        self.count += 1
        self.quiet = 0 if loud else self.quiet + 1
        if self.count > 40:                                     # longer talk is no call: rest until there is a pause (light on the processor)
            if self.quiet >= 8:
                self.rec = None
            return False
        done = self.rec.AcceptWaveform(data)
        text = json.loads(self.rec.Result()).get("text", "") if done else json.loads(self.rec.PartialResult()).get("partial", "")
        if self.quiet >= 8 and not done:
            text, done = json.loads(self.rec.FinalResult()).get("text", "") or text, True
        hit = called(text) > 0 or not known and self._both(text)
        if hit or self.quiet >= 8:
            self.rec = None
        if hit:
            self.why = "words"
            self.peak.clear()
        return hit


_load()
