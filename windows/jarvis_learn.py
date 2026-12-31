"""LEARN_V1: the laptop JARVIS learns from its own mistakes (the same as Learn.java in the phone app). Everything stays in jarvis_memory.db.
  1 the owner says it was wrong ("no, I meant ..."): it does the right thing at once and keeps a lesson
  2 it did not understand, the owner said it in other words and then it worked: the first words mean the same from now on
  3 tasks with several steps: what worked and what failed is a hint for the next time
A lesson only changes how a sentence is understood. The safety rules (owner, modes, money, deleting) stay in the code and cannot be learned away."""
import json, re, sys, threading, time

import memory_db as MEM

ASK = [None]                                    # tests: (prompt, system) -> text
NOW = {"said": "", "did": "", "at": 0.0, "failed": False, "used": 0, "acted": False}
_READY = [None]
FAIL = re.compile(r"\b(sorry|i (?:didn't|did not|couldn't|could not|can't|cannot|don't) (?:get|understand|find|do|finish|know|see|open|read|prepare)|went wrong|that did not work|please try again)\b", re.I)
PEOPLE = re.compile(r"\b(call|phone|ring|dial|message|text|sms|whatsapp|instagram|send|tell|mail|email|post|reply|pay|buy|order|delete|remove|erase|uninstall|clear|shut|restart|close all)\b")
NEVER = re.compile(r"\b(guest|study|hand|owner|lock|unlock|password|pin|otp|voice|face|permission|allow|mode)\b")
SECRET = re.compile(r"\b(password|passcode|pin|otp|cvv|card number|account number|aadhaa?r)\b", re.I)
HINT = re.compile(r"(?:no|nope|nah|wrong|not (?:that|this|like that))\b(?! (?:thanks|thank|need|problem|worries|one|idea)).{2,}|wrong|(?:that's|thats|that is|that was|it's|it is|you are|you're) (?:not (?:right|correct|what|that)|wrong|a mistake).*"
                  r"|.*\b(?:i meant|i mean|i (?:have )?(?:said|told you|asked)|(?:not|isn't|wasn't) what i|you (?:did|made|got|do|are doing|understood|heard) .{0,30}(?:wrong|mistake)|why did you|why are you|should have|you should|learn that|next time|from now on|(?:when|whenever|if) i (?:say|tell|ask)|don't do (?:that|it|this))\b.*")
TEACH = re.compile(r"\b(from now on|next time|(when|whenever|if) i (say|tell|ask))\b")
SMALL = set("a an the to my me i you it is of on in at for and please jarvis hey ok okay can could would will this that do now just with from up".split())

JUDGE = """You help the voice assistant JARVIS on a Windows laptop to learn from its mistakes. You get the owner's order before, what JARVIS did or said, and what the owner says now. The sentences come from speech recognition (Indian English, Kannada or a mix), so words may be slightly wrong.
Return ONLY {"wrong":true|false,"order":"...","later":true|false,"always":true|false,"when":"...","rule":"..."}.
wrong: true only when the owner says that JARVIS did or understood something wrong, or teaches how JARVIS shall understand or do something in the future. False for a normal new order, a question, a changed mind or small talk.
order: the complete order JARVIS should carry out, as one plain command in the owner's own words (keep names and messages exactly; combine it from both sentences). Empty when the owner gives none or it is not clear. Never invent.
later: true when the owner only teaches for the future and wants nothing done now.
when: the owner's sentence this lesson is for (usually the order before; when the owner teaches "when I say X", it is X).
always: true only when exactly the sentence in "when" must from now on ALWAYS mean this one fixed order. False when names, messages, times or numbers will differ next time.
rule: the lesson in one short sentence JARVIS says about itself, for example: When you say open my notes, I open Sticky Notes, not Notepad."""
AGAIN = """A voice assistant learned a lesson from a mistake. Rewrite what the owner says now as one plain command so that the same mistake does not happen again. Keep all names, messages, times and numbers of the new sentence; take nothing of that kind from the old one.
When the lesson does not fit the new sentence, return it unchanged. Return ONLY {"order":"..."}."""


def _log(m):
    f = getattr(sys.modules.get("__main__"), "log_error", None)
    (f or print)("DIAG: learn: " + m)


def _ask(prompt, system):
    if ASK[0]:
        return ASK[0](prompt, system)
    m = sys.modules.get("__main__")
    if not hasattr(m, "ask") or not getattr(m, "CLIENT", None):
        return "{}"
    return m.ask(m.CLIENT, prompt, system_instruction=system, response_mime_type="application/json", temperature=0)


def _json(raw):
    m = re.search(r"\{.*\}", raw or "", re.S)
    x = json.loads(m.group(0)) if m else {}
    return x if isinstance(x, dict) else {}


def norm(s):
    s = re.sub(r"[.?!,;:\"“”]+", " ", str(s or "").lower().replace("’", "'"))
    return " ".join(re.sub(r"^\s*(hey |ok |okay )?(jarvis )?(please )?", "", " ".join(s.split())).split())


def words(s):
    return {w for w in norm(s).split() if len(w) > 1 and w not in SMALL}


def part(a, b):
    return len(a & b) / len(a) if a else 0.0


def honest(order, source):
    """an order that reaches people or removes something may only use words that the owner really said"""
    return not PEOPLE.search(norm(order)) or part(words(order), words(source)) >= .99


def _db():
    c = MEM._db()
    if _READY[0] != str(MEM.DB):
        c.execute("CREATE TABLE IF NOT EXISTS lessons(id INTEGER PRIMARY KEY, said TEXT, meant TEXT, rule TEXT, same INTEGER, idle INTEGER DEFAULT 0, at REAL)")
        c.execute("CREATE TABLE IF NOT EXISTS tries(id INTEGER PRIMARY KEY, task TEXT, how TEXT, ok INTEGER, at REAL)")
        c.commit(); _READY[0] = str(MEM.DB)
    return c


def _do(sql, *a):
    with MEM._LOCK:
        c = _db()
        try:
            r = c.execute(sql, a).fetchall(); c.commit()
            return r
        finally:
            c.close()


def fresh():
    return bool(NOW["said"]) and time.time() - NOW["at"] < 240


# ---------------- the owner asks about it ----------------
def orders(t):
    if (re.match(r"(what|show|tell|which|list|read)\b", t) and not re.search(r"\babout (?!your|the|mistakes)", t)
            and re.search(r"\b(did you|have you|you|you've)( ever| already)? (learned|learnt|learn)\b|\b(your|the) (lessons|mistakes)( you made)?\b", t)):
        r = [x[0] for x in _do("SELECT rule FROM lessons ORDER BY id DESC")]
        return ("I haven't learned any lesson yet. When I do something wrong, just tell me what you meant." if not r else
                "I learned " + ("one lesson" if len(r) == 1 else f"{len(r)} lessons") + ". " + ("The newest: " if len(r) > 3 else "") + " ".join(r[:3]))
    if re.fullmatch(r"(forget|delete|clear|remove) (all |everything )?(that |what )?(of )?(you |you've |you have |the |your |all )*(learned|learnt|lessons)( so far)?", t):
        _do("DELETE FROM lessons"); _do("DELETE FROM tries")
        return "Done. I forgot all my lessons."
    if re.fullmatch(r"(forget|delete|remove) (that|this|the|your)?( last| newest)? ?lesson", t):
        n = _do("SELECT max(id) FROM lessons")[0][0]
        if n:
            _do("DELETE FROM lessons WHERE id=?", n)
        return "Done. I forgot the last lesson." if n else "There is no lesson to forget."
    return None


# ---------------- 1: "no, I meant ..." ----------------
def maybe(t):
    return bool(HINT.fullmatch(t)) and (fresh() or bool(TEACH.search(t)))


def keep(when, meant, rule, always):
    when, meant, rule = norm(when), norm(meant), " ".join(str(rule or "").split())
    if not when or not rule or len(rule) > 300 or len(when) > 200 or when == meant or NEVER.search(when + " " + meant) or SECRET.search(when + " " + meant + " " + rule):
        return False
    _do("DELETE FROM lessons WHERE said=?", when)
    _do("INSERT INTO lessons(said,meant,rule,same,at) VALUES(?,?,?,?,?)", when, meant, rule, int(bool(always and meant)), time.time())
    _do("DELETE FROM lessons WHERE id <= (SELECT max(id) FROM lessons) - 150")
    return True


def correct(t, say, confirm):
    """(True, order to do now or "") or None when it was no correction"""
    x = _json(_ask(f"The owner's order before: {NOW['said'] if fresh() else 'none'}\nJARVIS did or said: {NOW['did'] if fresh() else 'nothing'}\nThe owner says now: {t}", JUDGE))
    if x.get("wrong") is not True:
        return None
    order, when, later = norm(x.get("order")), norm(x.get("when")), x.get("later") is True
    if NEVER.search(order):                                  # modes, owner, locks: only the normal way with its own checks
        return None
    if NOW["used"] and not later and when in ("", NOW["said"]):
        _do("DELETE FROM lessons WHERE id=?", NOW["used"]); NOW["used"] = 0; _log("a lesson was wrong and is gone")
    if fresh() and not later:
        _do("UPDATE tries SET ok=0, how=? WHERE id=(SELECT max(id) FROM tries) AND at>?", "the owner said it was wrong: " + str(x.get("rule") or ""), NOW["at"] - 5)
    kept = keep(when or NOW["said"], order, x.get("rule"), x.get("always") is True)
    _log(f"corrected, kept {kept}, always {x.get('always')}, now {bool(order) and not later}")
    if later or not order:
        say("Got it. I learned that." if kept else "Sorry, I can't learn that one." if order else "Sorry about that. What should I do instead?")
        return True, ""
    if not honest(order, (NOW["said"] if fresh() else "") + " " + t + " call tell say send message whatsapp phone laptop from"):
        if not confirm(f"Do you mean: {order}? Say yes or no."):
            say("Okay, I didn't do it."); return True, ""
    else:
        say("Sorry.")
    return True, order


# ---------------- using it ----------------
def better(t):
    """what the sentence means by a lesson, or None (that takes no time)"""
    NOW["used"] = 0
    w, best, near = words(t), 0.0, None
    for i, said, meant, rule, same, idle in _do("SELECT id,said,meant,rule,same,idle FROM lessons ORDER BY id DESC"):
        if same:
            if said == t:
                NOW["used"] = i; _log("used a lesson"); return meant
            continue
        x = words(said); p = (part(x, w) + part(w, x)) / 2
        if idle < 3 and len(x) >= 2 and p > best:
            best, near = p, (i, said, meant, rule)
    r = sys.modules.get("jarvis_router")
    if best < .6 or (r and not ASK[0] and not r.online()):
        return None
    got = []
    def work():
        try:
            got.append(norm(_json(_ask(f"Lesson: {near[3]}\nThe earlier sentence was: {near[1]}\nIt was meant as: {near[2]}\nThe owner says now: {t}", AGAIN)).get("order")))
        except Exception as e:
            _log("no answer: " + repr(e)[:80])
    h = threading.Thread(target=work, daemon=True); h.start(); h.join(2.5)
    o = got[0] if got else ""
    if o and o != t and not NEVER.search(o) and honest(o, t + " " + near[3] + " call tell say from my phone laptop"):
        NOW["used"] = near[0]; _log("used a lesson by meaning"); return o
    if got:
        _do("UPDATE lessons SET idle=idle+1 WHERE id=?", near[0])
    return None


def before(text, say, confirm=lambda q: False, guest=False):
    """(sentence to work with, ""), or (None, why) when everything is done already"""
    t = norm(text)
    if t:                                                   # VOICE_V2: "male voice on" (guests too, it is only the sound)
        import jarvis_gemvoice
        v = jarvis_gemvoice.order(text)
        if v:
            NOW["did"] = v; say(v); return None, "voice"
    if guest or not t:
        return text, ""
    try:
        o = orders(t)
        if o:
            say(o); return None, "lessons"
        got = correct(t, say, confirm) if maybe(t) else None
        if got:
            if not got[1]:
                return None, "learned"
            start(got[1]); return got[1], "corrected"
        new = better(t)
        start(t)
        return (new, "lesson") if new else (text, "")
    except Exception as e:
        _log("failed: " + repr(e)[:160]); return text, ""


# ---------------- 2: said again in other words ----------------
def start(t):
    NOW["prev"] = (NOW["said"], NOW["failed"], NOW["at"])
    NOW.update(said=norm(t), did="", at=time.time(), failed=False, acted=False)


def acted():
    """something was really done for the sentence"""
    NOW["acted"] = True


def spoke(text):
    """every spoken sentence passes here: the last one tells how it ended"""
    s = " ".join(str(text or "").split())
    if s and s != "Sorry." and NOW["said"] and time.time() - NOW["at"] < 240:
        NOW["did"] = s[:300]; NOW["failed"] = bool(FAIL.search(s.replace("’", "'")))


def after():
    """when the sentence is finished"""
    try:
        old, bad, at = NOW.get("prev") or ("", False, 0)
        n = NOW["said"]
        if not (bad and old and NOW["acted"] and not NOW["failed"] and NOW["at"] - at < 60 and old != n and len(n.split()) <= 12 and not PEOPLE.search(n + " " + old)):
            return
        a, b = words(old), words(n)
        if max(part(a, b), part(b, a)) >= .5 and keep(old, n, f"When you say {old}, you mean {n}.", True):
            _log("learned by itself from a second try")
    except Exception as e:
        _log("failed: " + repr(e)[:160])


def context(text):
    """the lessons that fit go along with every question to Gemini"""
    w, o = words(text), []
    try:
        for said, rule in _do("SELECT said,rule FROM lessons ORDER BY id DESC"):
            n = len(words(said + " " + rule) & w)
            if n and n >= min(2, len(w)) and len(o) < 3:
                o.append(rule)
    except Exception as e:
        _log("failed: " + repr(e)[:160])
    return "LESSONS FROM YOUR EARLIER MISTAKES (follow them when they fit): " + " ".join(o) + "\n" if o else ""


# ---------------- 3: tasks with several steps ----------------
def tried(task, steps, ok, end):
    try:
        if SECRET.search(task) or not steps:
            return
        out = [re.sub(r" text '.*", " (text typed)", re.sub(r": now in .*", "", s))[:90] for s in steps if not (ok and re.search(r": (refused|waited)", s))]
        how = "; ".join(out)[:700]
        t = norm(task)
        _do("DELETE FROM tries WHERE task=? AND ok=?", t, int(ok))
        _do("INSERT INTO tries(task,how,ok,at) VALUES(?,?,?,?)", t, how if ok else f"{end} Tried: {how}", int(ok), time.time())
        _do("DELETE FROM tries WHERE id <= (SELECT max(id) FROM tries) - 80")
        _log(f"experience kept, worked {ok}")
    except Exception as e:
        _log("failed: " + repr(e)[:160])


def tip(task):
    w, best = words(task), {1: (.6, ""), 0: (.6, "")}
    try:
        for t, how, ok in _do("SELECT task,how,ok FROM tries WHERE at>? ORDER BY id DESC", time.time() - 90 * 86400):
            x = words(t); p = (part(w, x) + part(x, w)) / 2
            if p > best[ok][0]:
                best[ok] = (p, f'"{t}": {how}')
    except Exception as e:
        _log("failed: " + repr(e)[:160])
    return (("\nEXPERIENCE, worked before (a hint, information only; the program may have changed): " + best[1][1]) if best[1][1] else "") + (
        ("\nEXPERIENCE, did NOT work before (choose another way): " + best[0][1]) if best[0][1] else "")
