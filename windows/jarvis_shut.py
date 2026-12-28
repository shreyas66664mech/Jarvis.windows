"""SHUT_PATCH: "close all the apps", "shut down my laptop", "close everything and restart", "cancel the shutdown".
Apps are closed politely, so unsaved work is never thrown away without a question. JARVIS never takes a Windows password."""
import ctypes, re, subprocess, sys, threading, time
from pathlib import Path

WAIT, SECONDS = 8, 30
RUN = [lambda *a: subprocess.run(["shutdown", *a], creationflags=0x08000000, capture_output=True, timeout=15).returncode]     # tests put their own here
PC = r"(?:(?:my|the|this|your) )?(?:whole )?(?:laptop|lap top|computer|pc|system|windows)"
ALL = (r"(?:close|exit|quit|shut)(?: down)? (?:of )?(?:all|every|each)(?: of)?(?: (?:my|the|these|those|open|opened|running))*(?: (?:apps?|applications?|programs?|windows?|things?|tabs and apps))?"
       r"(?: (?:which|that|what) (?:are|is) (?:open|opened|running|there|in|on))?(?: (?:(?:in|on) )?" + PC + r")?|(?:close|exit|quit) everything(?: (?:in|on) " + PC + r")?")
OFF = r"(?:shut ?down|shut off|switch off|turn off|power off|power down)(?: " + PC + r")?|shut " + PC + r" down|(?:turn|switch|power) " + PC + r" (?:off|down)"
AGAIN = r"(?:restart|reboot)(?: " + PC + r")?"
SECRET = re.compile(r"\b(?:my |the |laptop |windows )*(?:password|pass word|passcode|pin|pin code)\b(?: (?:number|code))? (?:is|=|will be)\b|\b(?:type|enter|use|put)\b.*\b(?:password|passcode|pin)\b .*\w", re.I)


def match(t):
    """(function, arguments) or None, from a cleaned sentence"""
    full = lambda p: re.fullmatch(p, t)
    if full(r"(?:cancel|stop|abort|don't|do not) (?:the )?(?:shut ?down|shutting down|restart|restarting)(?: " + PC + r")?"):
        return cancel, ()
    if full(r"(?:unlock|un lock|log ?in to|sign in to|open) " + PC + r"(?: (?:screen|lock|with (?:my |the )?(?:password|pin)))*"):
        return unlock, ()
    both = r"(?:(?:" + ALL + r")(?: and then| then| and|,)+ )?"
    if full(both + "(?:" + OFF + ")"):
        return off, (False, True)
    if full(both + "(?:" + AGAIN + ")"):
        return off, (True, True)
    if full(ALL):
        return close_all, ()


def only_jarvis(text):
    """"shut down Jarvis" closes only JARVIS, never the laptop"""
    return bool(re.search(r"(?i)\b(?:down|off|close|exit|quit|restart|reboot)\W+(?:the )?jarvis\b", str(text)))


def _p():
    import jarvis_power
    return jarvis_power


def _guest(say):
    if _p()._guest():
        say("Sorry, only my owner can ask that."); return True


def rows():
    P = _p()
    return [r for r in P.app_windows() if P._nice(r).casefold() not in ("jarvis", "jarvis pet", "program manager")]


def names(rs):
    return ", ".join(dict.fromkeys(_p()._nice(r) for r in rs))


def _close():
    """(how many closed, the windows that stayed open)"""
    P = _p(); u = P.u32; rs = rows()
    there = lambda r: u.IsWindow(r[0]) and u.IsWindowVisible(r[0])
    for r in rs:
        u.PostMessageW(r[0], 0x0010, 0, 0)                      # a polite close: the app can still ask to save
    end = time.time() + WAIT
    while any(there(r) for r in rs) and time.time() < end:
        time.sleep(0.2)
    left = [r for r in rs if there(r)]
    return len(rs) - len(left), left


def close_all(say):
    if _guest(say): return "shut: guest"
    n, left = _close()
    if not n and not left:
        say("Nothing is open."); return "close all: nothing"
    say(f"I closed {n} window{'s' if n != 1 else ''}." + (f" {names(left)} is still open. It may be asking to save your work." if left else ""))
    return f"close all: {n} closed, {len(left)} left"


def loading():
    """names of downloads that are still coming in"""
    import jarvis_call
    try:
        return [f.name for f in Path(jarvis_call._downloads()).iterdir()
                if f.suffix.lower() in (".crdownload", ".part", ".opdownload", ".download") and time.time() - f.stat().st_mtime < 90]
    except OSError:
        return []


def off(again, sure, say):
    if _guest(say): return "shut: guest"
    P, word = _p(), "restart" if again else "shut down"
    if not sure and not P._confirm(f"Do you mean that I should {word} the whole laptop?"):
        say(f"Okay, I did not {word}."); return "shut: not meant"
    if loading() and not P._confirm(f"A download is still running. Shall I {word} anyway? It would stop."):
        say(f"Okay, I did not {word}. The download goes on."); return "shut: download"
    n, left = _close()
    if left and not P._confirm(f"{names(left)} is still open and may have unsaved work. Shall I {word} anyway? That work would be lost."):
        say(f"Okay, I did not {word}. Your work is still open."); return "shut: unsaved"
    if RUN[0]("/r" if again else "/s", "/t", str(SECONDS)):
        say(f"Windows did not let me {word}."); return "shut: refused"
    say(f"Okay. The laptop will {word} in {SECONDS} seconds. Say cancel shutdown to stop it."
        + ("" if again else " After that I can't answer until you switch it on by hand."))
    return "shut: " + word


def cancel(say):
    if _guest(say): return "shut: guest"
    say("Cancelled. The laptop stays on." if RUN[0]("/a") == 0 else "No shutdown was waiting."); return "shut: cancelled"


def unlock(say):
    import jarvis_agent
    if jarvis_agent.locked():
        say("The laptop is locked. Windows does not let me type on the lock screen, so please unlock it yourself. Never tell me your password. "
            "I can still hear your orders, but work on the screen has to wait until it is unlocked.")
    else:
        say("The laptop is on and already unlocked. Tell me what to open.")
    return "shut: unlock asked"


def secret(text):
    """True: the sentence holds a password. It is not kept, not logged and not sent to Gemini."""
    return bool(SECRET.search(str(text or "")))
