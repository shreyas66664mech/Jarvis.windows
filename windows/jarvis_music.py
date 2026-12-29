"""STRING_V113: music mode by voice: opens, closes and changes music_string.py (the string in the air)."""
import re, subprocess, sys, threading, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
ACTIONS = ("music_string",)
PROMPT = """
music_string:
Music mode: the owner wants to play music HIMSELF with his hands in the air in front of the laptop's camera (air guitar, a string between the fingers), or wants to end that, or wants another sound for it.
He pinches to fix strings in the air and strums them; he may also want all strings away or the last one removed.
target = on, off, an instrument (guitar, electric guitar, bass, harp, sitar, piano, organ, violin, flute, music box, synth, drums), chord and its name (chord C, chord D, chord E, chord F, chord G, chord A, chord Am, chord Bm, chord Dm, chord Em, chord B7, chord OPEN), how (he wants to see how music mode works), settings (its settings, the list of instruments), clear (all strings away, start again) undo (only the last string away), up or down (pitch half a step higher or lower), octave up, octave down, normal (the pitch as it was), real (show the six strings of a real guitar) or mine (back to his own strings). NOT for playing a song, a video or the radio. reply = "".
"""
SOUNDS = ("guitar", "electric guitar", "bass", "harp", "sitar", "piano", "organ", "violin", "flute", "music box", "synth", "drums")
CHORDS = ("C", "D", "E", "F", "G", "A", "Am", "Bm", "Dm", "Em", "B7", "OPEN")
WORDS = ("clear", "undo", "up", "down", "octave up", "octave down", "normal", "real", "mine", "how", "settings", "page off")
_INS = {"acoustic guitar": "guitar", "normal guitar": "guitar", "rock guitar": "electric guitar", "bass guitar": "bass", "synthesizer": "synth", "sci-fi": "synth", "scifi": "synth", "electronic": "synth", "bells": "music box", "bell": "music box", "drum": "drums", "drum set": "drums", "drum kit": "drums", "keyboard": "piano", "church organ": "organ"}
_ANY = "|".join(sorted(re.escape(x) for x in (*SOUNDS, *_INS)))
_ANY = "|".join(sorted(_ANY.split("|"), key=len, reverse=True))


def _chord(t):
    """"e minor chord", "em chord", "chord c", "g major" -> Em, C, G; None = no chord that is there"""
    if re.fullmatch(r"(?:(?:play|show|use|give me|change to) )?(?:the )?open strings|no chord", t):
        return "OPEN"
    m = re.fullmatch(r"(?:(?:play|show|use|give me|change to|switch to|go to)(?: me)? )?(?:the |a |an )?(chord )?([a-g]|see|be) ?(major|minor|m|7|seven)?( chords?)?(?: please)?", t)
    if not m or not (m[1] or m[4] or m[3] in ("major", "minor")):
        return None
    n = {"see": "C", "be": "B"}.get(m[2], m[2].upper()) + {"minor": "m", "m": "m", "7": "7", "seven": "7"}.get(m[3], "")
    n = {"B": "B7", "FM": "F"}.get(n, n)
    return n if n in CHORDS else None


def word(w):
    """an order for the window, in the one way it is written there; None = not one"""
    w = " ".join(str(w or "").split()); x = w.casefold()
    if x.startswith("chord "):
        return next(("chord " + c for c in CHORDS if c.casefold() == x[6:]), None) or (lambda c: c and "chord " + c)(_chord(x))
    x = _INS.get(x, x)
    return x if x in SOUNDS or x in WORDS or x in ("on", "off") else None


P = {"p": None, "sound": "guitar", "lock": threading.Lock()}
_NAME = r"(?:the |my )?(?:music(?:al)? (?:mode|strings?)|air (?:guitar|strings?|music)|string mode|guitar mode|magic strings?)"


def _main():
    return sys.modules.get("__main__")


def _log(m):
    f = getattr(_main(), "log_error", None)
    if f:
        f("DIAG: music: " + m)


def playing():
    p = P["p"]
    return p is not None and p.poll() is None


def plan(t):
    """t = clean lower-case words"""
    if not (playing() and "guitar mode" in t) and re.fullmatch(rf"(?:(?:stop|close|exit|end|quit|leave|turn off|switch off) {_NAME}|{_NAME} off|(?:turn|switch) {_NAME} off)", t):
        return "off"
    if playing() and re.fullmatch(r"(?:(?:show|open|put on|turn on|switch to) )?(?:the |a )?guitar mode(?: on)?", t):
        return "real"
    if playing() and t == "guitar mode off":
        return "mine"
    m = re.fullmatch(rf"(?:(?:open|start|turn on|switch on|begin|go to|i want|let me play|play)(?: the| my)? )?{_NAME}(?: on)?(?: (?:with|as|in)(?: the| a)? ({_ANY})(?: sound)?)?", t)
    if m:
        return word(m.group(1)) if m.group(1) else "on"
    if playing():
        if re.fullmatch(r"(?:stop|close|exit|quit)(?: (?:it|this|the music|the camera|playing))?|i am done|i'm done", t):
            return "off"
        c = _chord(t)
        if c:
            return "chord " + c
        if re.fullmatch(r"(?:(?:show|tell|teach)(?: me)? )?how (?:it|this|does (?:it|this)|do i|to|to use (?:it|this)|the (?:music mode|guitar))(?: works?| play(?: (?:it|this))?| use (?:it|this))?|(?:open |show )?(?:the )?(?:help|how it works)", t):
            return "how"
        if re.fullmatch(r"(?:open |show |go to )?(?:me )?(?:the |music )*(?:settings?|instruments?|list of instruments)", t):
            return "settings"
        if re.fullmatch(r"close (?:the )?(?:settings?|help|how it works|instruments?|page)|go back", t):
            return "page off"
        m = re.fullmatch(rf"(?:(?:change|switch|turn|set|make|use|play|give me|i want)(?: it| the sound| sound| that)?(?: to| into| as)?(?: the| a)? )?({_ANY})(?: sound| synth)?", t)
        if m:
            return word(m.group(1))
        if re.fullmatch(r"clear(?: it)?|(?:clear|remove|delete|take away|erase) (?:(?:all|everything|them)(?: (?:of )?(?:the |my )?strings)?|(?:the |my )?strings)|(?:start|begin) (?:again|over)|new strings", t):
            return "clear"
        if re.fullmatch(r"(?:remove|delete|clear|take away|erase|undo)(?: the)?(?: last)?(?: (?:string|one|1|line))|undo(?: it| that)?|go one back", t):
            return "undo"
        if re.fullmatch(r"(?:(?:show|open|put on|turn on|switch to|change to|go to|give me)(?: me)? )?(?:the |a )?(?:real guitar(?: strings| mode)?|guitar (?:strings|mode)|six strings)(?: on)?", t):
            return "real"
        if re.fullmatch(r"(?:(?:show|open|switch to|change to|go to|back to|go back to)(?: me)? )?(?:my|my own) strings(?: back)?|(?:real )?guitar mode off", t):
            return "mine"
        x = re.sub(r"\b(?:the|my|a|an|it|of|please|little|bit|make|to|guitar|strings?|sound)\b", " ", t); x = " ".join(x.split())
        m = re.fullmatch(r"(?:(?:(?:one|1) )?octave (up|higher|down|lower)|(?:up|go up|raise|higher|down|go down|lower) (?:one |1 )?octave)", x)
        if m:
            return "octave down" if re.search(r"\b(?:down|lower)\b", x) else "octave up"
        if re.fullmatch(r"(?:(?:turn |change |put |tune )?pitch (?:up|higher|down|lower)|(?:turn |raise|increase|lower|decrease|reduce|higher|tune) ?(?:up |down )?pitch|tune (?:up|down|higher|lower)|higher|lower|(?:one |1 |half )?(?:step |tone |note )?(?:up|down|higher|lower))", x):
            return "down" if re.search(r"\b(?:down|lower|decrease|reduce)\b", x) else "up"
        if re.fullmatch(r"(?:normal|reset|original|standard) (?:pitch|tuning)|(?:reset|pitch) (?:pitch|normal)|pitch zero", x):
            return "normal"
        if re.fullmatch(r"(?:change|switch)(?: the)? (?:sound|instrument)|(?:next|other|another) (?:sound|instrument)", t):
            return SOUNDS[(SOUNDS.index(P["sound"]) + 1) % len(SOUNDS)]
    return None


def _word(w):
    try:
        P["p"].stdin.write(w + "\n"); P["p"].stdin.flush(); return True
    except (OSError, ValueError, AttributeError):
        return False


def _bar(p):
    b = getattr(_main(), "BAR", None)
    if b and hasattr(b, "away"):
        b.away(p)


def stop():
    if playing():
        _word("close")
        try:
            P["p"].wait(5)
        except subprocess.TimeoutExpired:
            P["p"].terminate()
    P["p"] = None; _bar(None)


def run(want, say):
    m = _main(); want = word(want or "on") or "on"
    if want == "off":
        was = playing(); stop(); say("Music mode is off." if was else "Music mode is not open."); return "music: off"
    if want in WORDS or want.startswith("chord "):
        if not playing():
            say("Music mode is not open."); return "music: not open"
        _word(want); return "music: " + want
    if want in SOUNDS:
        P["sound"] = want
        if playing():
            _word(want); return "music: " + want                  # heard at the next pluck, nothing is said in between
    if playing():
        say("Music mode is already open."); return "music: open"
    import jarvis_power as POWER, jarvis_three as THREE
    if POWER._guest():
        say("Sorry, only my owner can open music mode."); return "music: guest"
    if THREE.guarding():
        say("Number Three is using the camera. Tell it to stop first."); return "music: guard"
    hand = getattr(m, "HAND", None)
    if hand and hand.on:
        hand.stop(); _log("hand mode off, one camera for one")
    with P["lock"]:
        exe = Path(sys.executable).with_name("pythonw.exe")
        P["p"] = p = subprocess.Popen([str(exe if exe.exists() else sys.executable), "-B", str(BASE / "music_string.py"), P["sound"]], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", cwd=str(BASE), creationflags=0x08000000)
    first, got = [], threading.Event()

    def read():
        for l in p.stdout:
            if not first:
                first.append(l.strip()); got.set()
            elif l.startswith("sound ") and l.strip()[6:] in SOUNDS:
                P["sound"] = l.strip()[6:]                         # chosen in its settings: also for the next time
            _log(l.strip())
        got.set()
    threading.Thread(target=read, daemon=True).start()
    say("Opening music mode.")
    got.wait(25); w = first[0] if first else ""
    if w == "ready":
        _bar(p); return "music: on, " + P["sound"]
    stop()
    say("I couldn't open the camera. Close other apps that use it and try again." if w == "nocamera" else "I couldn't use the loudspeaker." if w.startswith("nosound") else "Music mode did not start.")
    return "music: failed " + w


def act(action, target, message, heard, say):
    return run(word(target) or "on", say)
