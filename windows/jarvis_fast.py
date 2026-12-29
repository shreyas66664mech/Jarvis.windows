"""FAST_V1: quick answers. What this file does:

  race()     asks one Gemini model; if it is not back after 1.2 s a second model is asked too, and the first good answer wins
  Voice      the Windows voice inside JARVIS itself (before, it was a PowerShell program that could hang for half a minute)
  instant()  very common orders ("open YouTube", "play ...", "volume up", "thank you") are understood here without the internet.
             This is only the short cut: every other wording still goes to Gemini, which understands the meaning.
  apps       the list of installed apps is read once, so opening one takes no time
  Quiet      printing can never stop JARVIS (a lost log file did)"""
import json, os, queue, re, subprocess, sys, threading, time

LOG = [lambda m: None]
NO_WINDOW = 0x08000000


# ------------------------------------------------------------------ printing must never hurt
class Quiet:
    def __init__(self, stream):
        self._s = stream

    def write(self, t):
        try:
            return self._s.write(t)
        except Exception:
            return len(t)

    def flush(self):
        try:
            self._s.flush()
        except Exception:
            pass

    def __getattr__(self, n):
        return getattr(self._s, n)


def quiet_output():
    for n in ("stdout", "stderr"):
        s = getattr(sys, n)
        if s is not None and not isinstance(s, Quiet):
            setattr(sys, n, Quiet(s))


# ------------------------------------------------------------------ Gemini: the first good answer wins
SECOND, THIRD, LONGEST = 1.2, 3.5, 14.0
_speed, _rest, _plain, _lock = {}, {}, set(), threading.Lock()


def order(models):
    """the models that rest (limit reached, broken) go last; the others keep their order unless one was clearly slower lately"""
    now = time.time()
    with _lock:
        awake = [m for m in models if _rest.get(m, 0) <= now]
        rest = [m for m in models if m not in awake]
        first = awake[:2]
        if len(first) == 2 and _speed.get(first[0], 0) > _speed.get(first[1], 99) + 1.0:
            first.reverse()
        for m in awake[:2]:                                    # a slow one gets its chance again
            if m in _speed:
                _speed[m] *= 0.93
        return first + awake[2:] + rest


def note(model, seconds=None, error=""):
    with _lock:
        if seconds is not None:
            _speed[model] = 0.6 * _speed.get(model, seconds) + 0.4 * seconds
            _rest.pop(model, None)
        elif "429" in error:                                   # the free limit: of the day, or of the minute
            _rest[model] = time.time() + (3600 if re.search(r"PerDay|per day", error) else 40)
        elif re.search(r"50[0-9]|imeout|timed out|DEADLINE", error):
            _speed[model] = max(_speed.get(model, 0), 4.0)


def race(models, once, single=False):
    """once(model) -> text, or an exception"""
    todo, got, running, t0, last = order(list(models)), queue.Queue(), 0, time.time(), None

    def go(model):
        t = time.time()
        try:
            text = once(model)
            note(model, time.time() - t)
            got.put((model, text, None))
        except Exception as e:
            note(model, error=str(e))
            got.put((model, None, e))

    def begin():
        nonlocal running
        running += 1
        threading.Thread(target=go, args=(todo.pop(0),), daemon=True, name="JARVIS-Ask").start()

    begin()
    asked = 1
    while True:
        past = time.time() - t0
        nxt = (SECOND if asked == 1 else THIRD) if todo and not single and asked < 3 else LONGEST
        try:
            model, text, error = got.get(timeout=max(0.01, min(nxt, LONGEST) - past))
        except queue.Empty:
            if time.time() - t0 >= LONGEST:
                raise last or TimeoutError("Gemini did not answer in time")
            if todo and not single:
                begin(); asked += 1
            continue
        running -= 1
        if error is None:
            LOG[0](f"DIAG: Gemini answered in {time.time() - t0:.1f}s ({model}" + (f", {asked} asked)" if asked > 1 else ")"))
            return text
        last = error
        if not re.search(r"404|429|500|502|503|504|imeout|timed out|onnect|DEADLINE|RESOURCE", type(error).__name__ + " " + str(error)):
            raise error                                        # a wrong key or a wrong question: another model would say the same
        if todo:
            begin(); asked += 1
        elif not running:
            raise last


def once(client, types, contents, config):
    def ask(model):
        if model not in _plain:
            try:
                r = client.models.generate_content(model=model, contents=contents,
                                                   config=types.GenerateContentConfig(**config, thinking_config=types.ThinkingConfig(thinking_level="minimal")))
                return r.text or ""
            except Exception as e:
                if "INVALID_ARGUMENT" not in str(e) or "API key" in str(e):
                    raise
                _plain.add(model)                              # this model does not know "minimal": don't try it every time
        return client.models.generate_content(model=model, contents=contents, config=types.GenerateContentConfig(**config)).text or ""
    return ask


# ------------------------------------------------------------------ two questions at the same time
_ahead = {}


def ahead(key, work):
    """start the big question now, while the small one ("is this about a call?") is still on its way"""
    box = queue.Queue()

    def run():
        try:
            box.put((work(), None))
        except Exception as e:
            box.put((None, e))
    _ahead.clear()
    _ahead[key] = box
    threading.Thread(target=run, daemon=True, name="JARVIS-Ahead").start()


def take(key):
    """the answer that was asked ahead, or None"""
    box = _ahead.pop(key, None)
    if box is None:
        return None
    try:
        text, error = box.get(timeout=LONGEST + 1)
    except queue.Empty:
        return None
    if error:
        raise error
    return text


# ------------------------------------------------------------------ the Windows voice
class Voice:
    def __init__(self):
        self.s, self.lock, self.bad = None, threading.RLock(), 0

    def ready(self):
        with self.lock:
            if self.s is None and self.bad < 3:
                try:
                    import clr
                    clr.AddReference("System.Speech, Version=4.0.0.0, Culture=neutral, PublicKeyToken=31bf3856ad364e35")
                    from System.Speech.Synthesis import SpeechSynthesizer, VoiceGender
                    s = SpeechSynthesizer()
                    try:
                        s.SelectVoiceByHints(VoiceGender.Female)
                    except Exception:
                        pass
                    s.SetOutputToNull()
                    self.s = s
                except Exception as e:
                    self.bad += 1
                    LOG[0]("DIAG: voice: " + repr(e)[:200])
            return self.s is not None

    def make(self, text):
        """the sound of a sentence (a few hundredths of a second), without the silence that Windows puts around it"""
        import numpy as np
        from System.IO import MemoryStream
        from System.Speech.AudioFormat import AudioBitsPerSample, AudioChannel, SpeechAudioFormatInfo
        ms = MemoryStream()
        self.s.SetOutputToAudioStream(ms, SpeechAudioFormatInfo(HZ, AudioBitsPerSample.Sixteen, AudioChannel.Mono))
        self.s.Speak(text)
        self.s.SetOutputToNull()
        x = np.frombuffer(bytes(ms.ToArray()), dtype=np.int16)
        loud = np.where(np.abs(x) > 150)[0]
        return x[max(0, loud[0] - HZ // 50):loud[-1] + HZ // 12] if len(loud) else x[:0]

    def say(self, text, cancelled=lambda: False):
        """True = said (or stopped by the owner); False = use the old way"""
        if not re.search(r"\w", text):
            return True
        with self.lock:
            if not self.ready():
                return False
            t0, st = time.time(), {"done": threading.Event(), "began": 0.0, "error": None}
            try:
                x = self.make(text)
            except Exception as e:
                LOG[0]("DIAG: voice could not be made: " + repr(e)[:160])
                self.s = None; self.bad += 1
                return False
            threading.Thread(target=self._play, args=(x, cancelled, st), daemon=True, name="JARVIS-Voice").start()
            ok = st["done"].wait(len(x) / HZ + 5)
            if not ok or st["error"]:
                st["late"] = True                              # the old way says it now: never twice
                LOG[0]("DIAG: voice was not heard: " + (repr(st["error"])[:160] if st["error"] else "the loudspeaker hangs"))
                return False
            if st["began"] - t0 > 0.7:
                LOG[0](f"DIAG: voice started after {st['began'] - t0:.1f}s")
            return True

    @staticmethod
    def _play(x, cancelled, st):
        try:
            import sounddevice as sd
            # the "Sound Mapper" always goes to the loudspeaker or earphones that Windows uses at this moment
            dev = next((i for i, d in enumerate(sd.query_devices()) if d["max_output_channels"] and "Sound Mapper" in d["name"]), None)
            out = sd.OutputStream(samplerate=HZ, channels=1, dtype="int16", device=dev, latency="low")
            try:
                out.start()
                st["began"] = time.time()
                step = HZ // 20
                for i in range(0, len(x), step):
                    if cancelled() or st.get("late"):
                        out.abort(); return
                    out.write(x[i:i + step].reshape(-1, 1))
                out.stop()                                     # waits until the last word is out
            finally:
                out.close()
        except Exception as e:
            st["error"] = e
        finally:
            st["done"].set()


HZ = 22050
VOICE = Voice()


# ------------------------------------------------------------------ installed apps
_apps, _apps_at = [], [0.0]


def load_apps():
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"],
                             capture_output=True, timeout=40, creationflags=NO_WINDOW).stdout.decode("utf-8", "replace")
        got = json.loads(out)
        got = got if isinstance(got, list) else [got]
        _apps[:] = [(str(a["Name"]), str(a["AppID"])) for a in got if a.get("Name") and a.get("AppID")]
        _apps_at[0] = time.time()
        LOG[0](f"DIAG: {len(_apps)} installed apps known")
    except Exception as e:
        LOG[0]("DIAG: apps: " + repr(e)[:160])


def find_app(name, exact=False):
    n = " ".join(str(name or "").casefold().split())
    if not n:
        return None
    hit = [a for a in _apps if a[0].casefold() == n]
    if not hit and not exact:
        hit = sorted((a for a in _apps if n in a[0].casefold()), key=lambda a: len(a[0]))
    return hit[0] if hit else None


def open_app(name):
    """opens it and returns its real name, or "" (then the old, slower search is used)"""
    a = find_app(name)
    if not a:
        return ""
    try:
        os.startfile("shell:AppsFolder\\" + a[1])
        return a[0]
    except OSError:
        return ""


# ------------------------------------------------------------------ very common orders, understood at once
_HEAD = r"^(?:(?:hey|ok|okay|please|now|so|just|jarvis|can you|could you|will you|would you|i want you to) )+"
_TAIL = r"(?: (?:please|now|for me|jarvis|quickly))+$"
_ANY = {"some song", "some songs", "a song", "songs", "song", "some music", "music", "any song", "some good songs", "some good music", "the some song", "any music"}
_SITES = {"google": "https://www.google.com/", "gmail": "https://mail.google.com/", "google maps": "https://www.google.com/maps", "github": "https://github.com/", "chat gpt": "https://chatgpt.com/", "chatgpt": "https://chatgpt.com/"}
_ALIAS = {"you tube": "youtube", "google chrome": "chrome", "whats app": "whatsapp", "insta": "instagram", "calc": "calculator", "file explorer": "files", "explorer": "files", "my files": "files", "microsoft edge": "edge", "microsoft word": "word", "microsoft excel": "excel"}
_TALK = {
    r"(thank you|thanks|thank you so much|thanks a lot)( jarvis)?": "You're welcome{n}.",
    r"(good boy|good job|well done|very good|nice|nice work|great|good|super|excellent)( jarvis)?": "Thank you{n}.",
    r"(hello|hi|hey there|hello there)( jarvis)?": "Hello{n}. What can I do for you?",
    r"(good (morning|afternoon|evening))( jarvis)?": "{g}{n}.",
    r"(how are you|how are you doing)( today| jarvis)?": "I'm doing well{n}, thank you. What can I do for you?",
    r"(are you there|can you hear me|are you listening)( jarvis)?": "Yes{n}, I'm here.",
}


def words(text):
    t = " ".join(re.sub(r"[^a-z0-9'%+.& ]", " ", str(text or "").casefold().replace("’", "'")).split()).strip(" .")
    return re.sub(_TAIL, "", re.sub(_HEAD, "", t)).strip(" .")


def instant(text, apps=(), owner=""):
    """the finished command for a very common order, or None = ask Gemini"""
    if not str(text or "").isascii():
        return None
    t = words(text)
    if not t:
        return None

    def cmd(action, target, reply):
        return {"heard": str(text), "action": action, "target": target, "message": "", "reply": reply, "lang": "en-IN", "reply_en": "", "_instant": True}

    for p, say in _TALK.items():
        m = re.fullmatch(p, re.sub(r"^(hey|ok|okay) ", "", " ".join(str(text).casefold().strip(" .!?").replace(",", " ").split())))
        if m:
            h = time.localtime().tm_hour
            return cmd("answer", "", say.format(n=f", {owner}" if owner else "", g="Good morning" if h < 12 else "Good afternoon" if h < 17 else "Good evening"))
    # music: also "open YouTube and play ...", which used to become a long screen task
    m = re.fullmatch(r"(?:(?:open|launch|start|go to) (?:the )?you ?tube and (?:then )?(?:play|search|search for|find|put on) (?:the |me )?(.{2,80}))|(?:play (?:me )?(.{2,80}) (?:on|in|from) (?:the )?you ?tube)|(?:play (?:the |me )?(.{2,60}))", t)
    if m:
        what = (m.group(1) or m.group(2) or m.group(3)).strip()
        what = re.sub(r"^(song|songs|video|the) (?=\w)", "", re.sub(r" (?:on|in|from) (?:the )?you ?tube$", "", what))
        if re.search(r"\b(and|then|after|when|my|this|that|it|again|next|previous|game|chess|spotify|pause|file|folder|download\w*|computer|laptop|louder)\b", what) and what not in _ANY:
            return None
        if what in _ANY:
            return cmd("youtube", "popular songs", "Playing some songs.")
        return cmd("youtube", what, f"Playing {what}.")
    m = re.fullmatch(r"(?:open|launch|start) (?:up )?(?:the |my )?([a-z0-9][a-z0-9 .+&]{1,30}?)(?: app| application| website)?", t)
    if m:
        n = _ALIAS.get(m.group(1), m.group(1))
        nice = {"youtube": "YouTube", "whatsapp": "WhatsApp"}.get(n, n.title())
        if n in ("settings", "files", "camera"):               # they have their own code
            return None
        if n in apps:
            return cmd("app", n, f"Opening {nice}.")
        if n in _SITES:
            return cmd("website", _SITES[n], f"Opening {nice}.")
        a = find_app(n, exact=True)
        return cmd("app", a[0], f"Opening {a[0]}.") if a else None
    if re.fullmatch(r"(?:turn |put )?(?:the )?(?:volume|sound)(?: a bit| a little)? up|(?:increase|raise) (?:the )?(?:volume|sound)|(?:make it )?louder", t):
        return cmd("control", "volume_up", "")
    if re.fullmatch(r"(?:turn |put )?(?:the )?(?:volume|sound)(?: a bit| a little)? down|(?:decrease|reduce|lower) (?:the )?(?:volume|sound)|(?:make it )?quieter", t):
        return cmd("control", "volume_down", "")
    if re.fullmatch(r"(?:pause|resume)(?: (?:it|the (?:song|music|video)|music|video))?", t):
        return cmd("control", "play_pause", "")
    if re.fullmatch(r"(?:play )?(?:the )?next (?:song|video|track|one)|skip (?:this |the )?(?:song|track)", t):
        return cmd("media", "next", "")
    return None


def for_people(text):
    """"open contacts and call Kushal": that is a call, not a task on the screen. Gemini decides, not the word "open"."""
    t = words(text)
    return bool(re.search(r"\b(and|then)\b.*\b(call|phone|ring|dial|message|whatsapp|text) (?!box\b|file\b|field\b)\w+", t) or re.search(r"\b(and|then) (?:\w+ ){0,2}(play|put on) ", t))


# ------------------------------------------------------------------ speaking while the work already begins
_talk = [None]


def talk(work):
    t = threading.Thread(target=work, daemon=True, name="JARVIS-Talk")
    _talk[0] = t
    t.start()


def talked(limit=60):
    t, _talk[0] = _talk[0], None
    if t and t is not threading.current_thread():
        t.join(limit)


# ------------------------------------------------------------------ "stop" while an agent works
def really_stop(result):
    """Only a clear, short, finished "stop" counts. The first version also believed half-heard sounds, and noise ended the tasks."""
    w = result.get("result") or []
    said = " ".join(x.get("word", "") for x in w)
    if not re.fullmatch(r"(?:(?:hey|ok|okay|please) )?(?:jarvis )?(?:stop|stop it|stop that|stop now|cancel|cancel it|cancel that)(?: jarvis| now| please)?", said):
        return ""
    sure = min(float(x.get("conf", 0)) for x in w if x.get("word") in ("stop", "cancel"))
    return said if sure >= 0.85 else ""


def _warm_voice():
    """the very first opening of the loudspeaker can take seconds: do it silently now, so that the greeting does not wait for it"""
    VOICE.ready()
    import numpy as np
    t, st = time.time(), {"done": threading.Event(), "began": 0.0, "error": None}
    Voice._play(np.zeros(HZ // 10, dtype=np.int16), lambda: False, st)
    LOG[0](f"DIAG: loudspeaker ready after {time.time() - t:.1f}s" + (" " + repr(st["error"])[:120] if st["error"] else ""))


def start(log):
    LOG[0] = log
    threading.Thread(target=_warm_voice, daemon=True).start()
    threading.Thread(target=load_apps, daemon=True).start()
