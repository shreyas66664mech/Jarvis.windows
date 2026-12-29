"""MEANING_PATCH: what does the owner MEAN? The exact sentences in jarvis_call.py and jarvis_power.py are only the quick way.
A sentence that sounds like one of those features but is said in another way goes to Gemini, which tells the meaning.
NAMES_PATCH: names and connecting a phone are not calls.
Nothing is done here. The features themselves still check guest mode, ask yes or no, and so on."""
import json, re, sys, threading, time

_CACHE, _LOCK = {}, threading.RLock()
ASK = [None]                       # tests put their own ask(prompt, system) here

# only sentences with one of these words are worth asking about; all others stay as quick as before
CALLING = re.compile(r"\b(call\w*|phone\w*|ring\w*|rang|mobile|cell|dial\w*|buzz|contact me|reach me|notify|notification|inform\w*|alert|ping|"
                     r"update me|let me know|lemme know|tell me (when|once|after|if|as soon)|(give|send|drop) me an? \w+|get back to me|remind me (when|once)|"
                     r"(when|once|after|as soon as|till|until) .*(done|finish\w*|complet\w*|over|ready|downloaded|ends?)|"
                     r"(i'm|i am|im|i'll be|i will be|i have to|i need to|i'll) (\w+ )?(go|going|leaving|leave|outside|out|away|stepping|heading))\b"
                     r"|ಕರೆ|ಕಾಲ್|ಫೋನ್|ತಿಳಿಸು|ಹೇಳು", re.I)
FEATURE = re.compile(r"\b((shut|switch|turn|power)\w* (.* )?(off|down)|shut\w*|restart\w*|reboot\w*|unlock\w*|clos\w+|quit|exit|weather|temperature|rain\w*|umbrella|climate|forecast|(hot|cold|sunny) .*(outside|today|tomorrow|now)|news|headlines?|"
                     r"happening in|windows?|minimi\w+|maximi\w+|(left|right) (side|half)|other (screen|monitor)|volume|loud\w*|quiet\w*|mute\w*|"
                     r"research\w*|find out (everything|all|more)|investigate|undo|revert|take (it|that) back|every (day|morning|evening|night|week\w*)|"
                     r"(see|watch|show|view|look|display|stream\w*) .*(laptop|computer|pc|system|doing|there|live|display|desktop)|daily|disturb|dash ?boards?|(your|jarvis|jarvis's) (own |main |home )*(screen|window|panel|interface|page|face)|(show|hide) yourself|screen\w*|camera|web ?cam|room|house|home|going on|happening|arrow|cursor|pointer|mouse|click\w*)\b|ಹವಾಮಾನ|ಮಳೆ|ಸುದ್ದಿ", re.I)
PLAIN = re.compile(r"^(hey |ok |okay |please |jarvis )*(open|launch|start|close|play) (?!.*\b(and|then|when|once|after)\b)\S+( \S+){0,3}$", re.I)

SYSTEM = """You find out what the owner of a laptop assistant called JARVIS means. The sentence comes from speech recognition, so words may be
slightly wrong, and it may be in English, Kannada or a mix. Judge the MEANING, never the exact words. Return ONLY this JSON object:
{"call":"none|now|timer|done","task":"","minutes":0,"about":"","command":""}

"call": does the owner want JARVIS (this laptop) to reach the OWNER on the owner's own phone? When the sentence has no wish at all to be reached (called, rung, buzzed, pinged, told, informed), it is ALWAYS "none": "finish up everything and switch the machine off" is no call, its "command" is close all apps and shut down.
- "done": reach the owner when a piece of work is finished. Any wording: give me a ring once it's over, let me know when it is ready, buzz my phone after
  that, inform me on my mobile, I'm leaving, tell me when it's complete, get back to me when finished.
- "timer": reach the owner after some time or at a clock time. "minutes" = minutes from now, "about" = what it is about.
- "now": ring the owner's phone right now, also to test it or to find a lost phone.
- "none": everything else. Calling or messaging ANOTHER person (call mom, tell Rahul to call me, inform my friend I'm outside), a reminder that is only
  spoken (remind me at 5 to drink water), telling which NAME to use (call me Ravi, I will call you Ultron), connecting or pairing a phone with this laptop, a question about calls, settings of a phone, or a plain task without any wish to be told afterwards.
"task": only for "done": the work itself as a clear English order for the laptop, WITHOUT the part about calling and WITHOUT that the owner goes away.
  Keep every detail, names, web addresses and numbers, also how long the work may take ("research TOPIC for 5 minutes"). When a file or program has to be fetched, start with "download". "" only when the sentence does not say WHICH work
  (when the download is finished, once this is over). When it names the work (after completing the research on TOPIC, once you downloaded NAME), that is the task.
"command": only when call is "none" and the WHOLE request is exactly one of these features: write it in exactly this form, else "".
  weather today | weather tomorrow | weather in CITY today | weather in CITY tomorrow | news | news about TOPIC
  minimise APP | maximise APP | switch to APP | put APP on the left side | put APP on the right side | move APP to the other screen
  close everything except APP | what windows are open | set the volume to NUMBER | set APP volume to NUMBER | volume up by NUMBER | volume down by NUMBER | mute APP | unmute
  research TOPIC for NUMBER minutes | research TOPIC | how is the research going | stop the research | open the report
  show my screen (the owner is on the phone and wants to SEE the laptop screen or what is going on there, live) | stop showing my screen
  show my camera (the owner is on the phone and wants to SEE through the laptop's camera: the room, who is there, what is in front of the laptop) | stop showing my camera
  move the arrow up by NUMBER | move the arrow down by NUMBER | move the arrow left by NUMBER | move the arrow right by NUMBER | move the arrow to THING | click | right click | double click | right click on THING (the mouse arrow, also called cursor or pointer; 100 is a little, 250 normal, 600 a lot)
  call PERSON and say MESSAGE (JARVIS shall phone ANOTHER person and speak to them for the owner. MESSAGE: complete, exactly as the owner means it, in the owner's own I-form. NOT when the owner only wants to be connected (call mom), and NOT for a written message)
  open the dashboard | close the dashboard (JARVIS's own window: his main screen, panel or interface; NOT the dashboard of a website or another app)
  close all apps | shut down the laptop | restart the laptop | close all apps and shut down | cancel the shutdown | unlock the laptop (the WHOLE laptop; NOT closing JARVIS or one app, NOT switching off a light, wifi or alarm)
  undo what you did | every day at H MM am/pm tell me the weather | every DAY at H MM am/pm remind me to THING | what are my routines
  quiet hours from H am/pm to H am/pm | quiet hours off
  Several different jobs in one sentence, opening an app or a website, general knowledge, talk,
  a question about a fact (who, what, when did; tell me when something happened is NOT research: research needs words like research, find out everything, report), or anything you are not sure about: "command" is ""."""


def _ask(prompt):
    if ASK[0]:
        return ASK[0](prompt, SYSTEM)
    m = sys.modules.get("__main__")
    if not hasattr(m, "ask") or not getattr(m, "CLIENT", None):
        return "{}"
    r = sys.modules.get("jarvis_router")
    if r and not r.online():                                # ROUTER_PATCH: no internet: do not wait for it
        return "{}"
    return m.ask(m.CLIENT, prompt, system_instruction=SYSTEM, response_mime_type="application/json", temperature=0)


def _think(text):
    """The meaning as a dict; {} when unknown. The same sentence is asked only once."""
    key = " ".join(str(text or "").casefold().split())
    with _LOCK:
        old = _CACHE.get(key)
        if old and time.time() - old[0] < old[2]:
            return old[1]
        got, keep = {}, 30                                  # no internet: do not ask again for this sentence for 30 seconds
        try:
            raw = _ask(f"The time is {time.strftime('%A %H:%M')}. The owner said: {json.dumps(str(text)[:400], ensure_ascii=False)}")
            m = re.search(r"\{.*\}", raw or "", re.S)
            x = json.loads(m.group(0)) if m else {}
            if isinstance(x, dict):
                got, keep = x, 120
        except Exception as e:
            _log("not available: " + repr(e)[:120])
        while len(_CACHE) > 60:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = (time.time(), got, keep)
        if got.get("call") not in (None, "", "none") or got.get("command"):
            _log(json.dumps(got, ensure_ascii=False)[:200])
        return got


def _log(m):
    f = getattr(sys.modules.get("__main__"), "log_error", None)
    (f or print)("DIAG: meaning: " + m)


def _worth(text):
    t = str(text or "").strip()
    return 5 < len(t) <= 400 and not PLAIN.match(t)


def needed(text):
    """FAST_V1: will this sentence be asked about at all?"""
    return _worth(text) and bool(FEATURE.search(text) or CALLING.search(text))


def call(text):
    """(kind, rest) like jarvis_call.match, or None"""
    if not _worth(text) or not CALLING.search(text):
        return None
    x = _think(text)
    kind, s = str(x.get("call") or ""), lambda k: str(x.get(k) or "").strip()
    if kind == "now":
        return "test", ""
    if kind == "timer":
        try:
            n = round(float(x.get("minutes") or 0))
        except (TypeError, ValueError):
            return None
        return ("timer", (n, s("about"))) if 0 < n <= 720 else None
    if kind == "done":
        running = re.fullmatch(r"(?i)(?:finish |complete |do )?(?:this|that|the|it|these|my|current|running)?(?: (?:current|running))? ?(?:downloads?|downloading|research|task|work|job|it)?", s("task"))
        return ("wait", "") if running or len(s("task")) < 4 else ("task", s("task")[:300])
    return None


def command(text):
    """The same wish in the words that jarvis_power.py knows, or "" """
    if not _worth(text) or not (FEATURE.search(text) or CALLING.search(text)):
        return ""
    x = _think(text)
    return "" if str(x.get("call") or "none") != "none" else str(x.get("command") or "").strip()[:200]
