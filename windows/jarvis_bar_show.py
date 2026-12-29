"""BAR_V112: JARVIS's side of the bar at the top of the screen: when it opens, what it says, when the card opens."""
import json, os, re, subprocess, sys, threading, time
from pathlib import Path
import jarvis_bar_link as L
import jarvis_names as NAMES      # NAMES_PATCH

BASE = Path(__file__).resolve().parent
QUIET = 180                 # after 3 minutes without a word from the owner the bar closes; "Hey Jarvis" opens it again
S = {"open": False, "portal": False, "open_t": 0.0, "shut_t": 0.0, "touch": 0.0, "speaking": False, "line": "", "stay": 0.0,
     "card": None, "card_end": 0.0, "say_t": 0.0, "say_len": 1.0, "n": 0}
B = {"bridge": None, "viz": {}, "ask": None, "log": lambda m: None, "on": False}
_lock = threading.RLock()


def start(bridge, viz, ask, log):
    """ask(prompt) -> text from the AI"""
    B.update(bridge=bridge, viz=viz, ask=ask, log=log, on=True)
    threading.Thread(target=_tell, name="JARVIS-Bar", daemon=True).start()


def open_bar(portal=True):
    with _lock:
        now = time.time()
        S["touch"] = now
        if S["open"]:
            return
        S.update(open=True, portal=portal, open_t=now, card=None, line="", stay=0.0)
    B["log"]("DIAG: bar opened")


def close_bar():
    with _lock:
        if not S["open"]:
            return
        S.update(open=False, shut_t=time.time(), card=None, line="", stay=0.0)
    B["log"]("DIAG: bar closed")


def away(p):
    """COUNCIL_V113: hidden while this program (the hologram) runs; None = back"""
    S["away"] = p


def is_open():
    return S["open"]


def touch():
    S["touch"] = time.time()


def tired():
    b = B["bridge"]
    return S["open"] and not S["speaking"] and not (b and b.dashboard_visible) and time.time() - S["touch"] > QUIET


# ------------------------------------------------------------ what is said
def explains(text):
    """a real explanation gets the card; "Okay", "Opening YouTube" stay in the small bar"""
    t = str(text or "").strip()
    return len(t.split()) >= 14 or len(t) >= 95


PROMPT = """JARVIS answers its owner by voice. Make the picture card that is shown while it speaks.
Owner asked: {q}
JARVIS says: {a}
Reply with JSON only: {{"kind":"","title":"","steps":[{{"name":"","text":""}}]}}
kind = 1 or 2 words for what this is, such as CONCEPT EXPLANATION, HOW TO, NEWS, WEATHER, YOUR DAY, ANSWER.
title = the topic in 1 to 4 words.
steps = 2 to 4 points in the order JARVIS says them. name = 1 to 3 words. text = at most 9 words.
Only facts from what JARVIS says; for a school or science concept you may add well-known facts. Never invent personal facts.
Write in the language of what JARVIS says."""


def outline(question, text):
    """the card from the AI, or None"""
    try:
        raw = B["ask"](PROMPT.format(q=str(question or "")[:300], a=str(text)[:1800]))
        return clean(json.loads(re.search(r"\{.*\}", raw, re.S)[0]))
    except Exception as e:
        B["log"]("DIAG: bar card: " + repr(e)[:200])
        return None


def clean(o):
    line = lambda v, n: " ".join(str(v or "").split())[:n]
    steps = [[line(s.get("name"), 40), line(s.get("text"), 120)] for s in (o.get("steps") or [])[:4] if isinstance(s, dict)]
    steps = [s for s in steps if s[0] or s[1]]
    title = line(o.get("title"), 60)
    return {"kind": line(o.get("kind"), 24) or "ANSWER", "title": title, "steps": steps} if title and steps else None


def plain(question, text):
    """without the AI: the sentences themselves"""
    parts = [p.strip() for p in re.split(r"(?<=[.!?।])(?<!\b[A-Z]\.)(?<!\b(?:Mr|Dr|Ms|St)\.)(?<!\bMrs\.)\s+", str(text)) if p.strip()]
    while len(parts) > 4:                                       # join short neighbours instead of losing the end
        i = min(range(len(parts) - 1), key=lambda k: len(parts[k]) + len(parts[k + 1]))
        parts[i:i + 2] = [parts[i] + " " + parts[i + 1]]
    q = re.sub(r"^(hey |ok |okay )?(jarvis[ ,]*)?((please|can you|could you|tell me|explain|what is|what are|who is|about|the|a|an|me|to)\s+)*", "", " ".join(str(question or "").split()), flags=re.I)
    return {"kind": "ANSWER", "title": " ".join(q.strip(" ?.!").split()[:5]) or NAMES.bot(), "steps": [["", p] for p in parts] or [["", str(text)]]}


def say(text):
    """JARVIS starts to speak"""
    text = " ".join(str(text or "").split())
    if not text or not B["on"]:
        return
    with _lock:
        S["n"] += 1
        n, now = S["n"], time.time()
        words = max(len(text.split()), len(text) / 7)
        S.update(speaking=True, line=text, say_t=now, say_len=max(1.0, words / 2.6), card=None)
        S["touch"] = now
    if explains(text) and not B["bridge"].dashboard_visible:      # the dashboard (and a lesson) has its own big screen
        threading.Thread(target=_make, args=(n, text), daemon=True).start()


def said():
    with _lock:
        now = time.time()
        words = len(S["line"].split())
        S.update(speaking=False, stay=now + 2.0, touch=now, card_end=now + max(5.0, min(12.0, words * 0.12)))


def _make(n, text):
    b, box = B["bridge"], []
    q = b.last_user if b else ""
    t = threading.Thread(target=lambda: box.append(outline(q, text)), daemon=True)
    t.start(); t.join(1.8)                                      # it speaks already; the bar shows the words meanwhile
    c = (box[0] if box else None) or plain(q, text)
    with _lock:
        if S["n"] != n:
            return
        if not S["speaking"] and time.time() > S["card_end"]:
            return
        S["card"] = dict(c, id=n, born=time.time())


# ------------------------------------------------------------ telling the bar
def picture():
    """what the bar should show now"""
    b, v, now = B["bridge"], B["viz"], time.time()
    with _lock:
        c = S["card"]
        if c and not S["speaking"] and now > S["card_end"]:
            c = S["card"] = None
        status = str(b.status if b else "").upper()
        heard = now - v.get("t", 0) < 0.5
        think = any(w in status for w in ("PROCESSING", "THINKING", "WORKING"))
        mode = "speak" if S["speaking"] else "think" if think else "listen" if heard and S["open"] else "idle"
        line, mine = "", False
        if S["speaking"] or now < S["stay"]:
            line = S["line"]
        elif think and S["open"]:
            line, mine = str(b.last_user or ""), True
        out = {"t": now, "open": S["open"], "portal": S["portal"], "open_t": S["open_t"], "shut_t": S["shut_t"], "dash": bool(b and b.dashboard_visible),
               "mode": mode, "mic": min(1.0, v.get("mic", 0) / 3000.0) if heard else 0.0, "speaking": S["speaking"], "line": line[:200], "mine": mine,
               "away": bool(S.get("away") and S["away"].poll() is None), "stay": S["stay"], "name": NAMES.bot(), "work": "WORKING" in status,
               "guest": bool(getattr(b, "guest", False))}      # PILL_V1: the colour
        if c:
            k = len(c["steps"])
            at = int((now - S["say_t"]) / S["say_len"] * k) if S["speaking"] else k - 1
            out["card"] = {"id": c["id"], "kind": c["kind"], "title": c["title"], "steps": c["steps"],
                           "now": max(0, min(k - 1, at)), "shown": int((now - c["born"] - 0.3) / 0.28)}
        return out


def _tell():
    test = bool(os.environ.get("JARVIS_BAR_TEST"))
    slot, proc, tries, nxt = L.state(test), None, 0, 0
    exe = Path(sys.executable).with_name("pythonw.exe")
    while B["on"]:
        try:
            slot.put(picture())
            if time.time() > nxt:                               # the bar's own window program; started again if it ever stops
                nxt = time.time() + 5
                if (proc is None or proc.poll() is not None) and tries < 5:
                    tries += 1
                    proc = subprocess.Popen([str(exe if exe.exists() else sys.executable), str(BASE / "jarvis_bar.py")] + (["--test"] if test else []),
                                            cwd=str(BASE), creationflags=0x08000000)
        except Exception as e:
            B["log"]("DIAG: bar: " + repr(e)[:200])
            time.sleep(1)
        time.sleep(0.04)
