"""SMART TOOLS for JARVIS (voice only):
  "what's on my screen" / "explain this screen" / "read this error"  -> Gemini looks at a screenshot
  "summarise what I copied" / "translate what I copied (to Kannada)" / "read what I copied"
  "focus mode 25 minutes" / "start focus" / "stop focus" / "how much focus time is left"
Nothing here is sent anywhere except the screenshot / copied text going to Gemini when you ask.
"""
import ctypes
import io
import re
import threading
import time

SCREEN_PROMPT = ("You are JARVIS. The owner shows you a screenshot of their laptop screen. "
                 "Answer their question about it in two to four short spoken sentences, simply, like to a beginner. "
                 "If there is an error message, say what it means and the one most likely fix. No markdown.")
CLIP_PROMPT = ("You are JARVIS. Work on the owner's copied text as asked. Answer in plain spoken sentences, "
               "short, no markdown, no lists.")


# ------------------------------------------------------------------ triggers
def screen_command(t):
    t = " " + re.sub(r"[^a-z' ]", " ", str(t or "").casefold()) + " "
    if re.search(r" (what'?s|what is|whats) (on|in) (my|the|this) (screen|display) "
                 r"| (explain|read|check|describe|look at|see) (my |the |this )?(screen|display|error|window) "
                 r"| what does (this|my|the) (screen|error) (say|mean) | (what|which) error is this ", t):
        return t.strip()
    return None


def clip_command(t):
    """Returns ("summary" | "translate" | "read" | "explain", language) or None."""
    t = " " + re.sub(r"[^a-z ]", " ", str(t or "").casefold()) + " "
    if not re.search(r" (i )?(copied|clipboard|copy text) ", t):
        return None
    lang = "Kannada"
    m = re.search(r" (?:to|in|into) (kannada|hindi|english|tamil|telugu|malayalam|marathi|french|spanish|german|japanese) ", t)
    if m:
        lang = m.group(1).capitalize()
    if re.search(r" (summari[sz]e|summary|short|shorten|brief) ", t):
        return ("summary", lang)
    if re.search(r" translat", t):
        return ("translate", lang)
    if re.search(r" (explain|meaning|what does) ", t):
        return ("explain", lang)
    if re.search(r" (read|say|speak|tell me) ", t):
        return ("read", lang)
    return None


def focus_command(t):
    """("start", minutes) | ("stop", 0) | ("status", 0) | None"""
    t = " " + re.sub(r"[^a-z0-9 ]", " ", str(t or "").casefold()) + " "
    if not re.search(r" (focus|pomodoro|study timer|concentration) ", t) or re.search(r" (assist|settings|setting|window) ", t):
        return None                                  # "focus assist" / "focus settings" is the Windows setting
    if re.search(r" (stop|end|cancel|finish|off|quit) ", t):
        return ("stop", 0)
    if re.search(r" (how much|how long|left|remaining|status) ", t):
        return ("status", 0)
    if re.search(r" (start|begin|on|mode|session|for|timer) ", t):
        m = re.search(r" (\d{1,3}) (min|minute|minutes|mins) ", t)
        return ("start", max(1, min(180, int(m.group(1)))) if m else 25)
    return None


# ------------------------------------------------------------------ screen
def screenshot_part(types, max_side=1400):
    from PIL import ImageGrab
    img = ImageGrab.grab(all_screens=False).convert("RGB")
    s = max_side / max(img.size)
    if s < 1:
        img = img.resize((int(img.width * s), int(img.height * s)))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg")


def explain_screen(ask, client, types, question, hide=None, show=None):
    """hide/show: optional functions to move the dashboard out of the way for the picture."""
    try:
        if hide:
            hide(); time.sleep(0.6)
        part = screenshot_part(types)
    finally:
        if show:
            show()
    q = question if len(question) > 12 else "What is on my screen?"
    return ask(client, [part, "Owner asks: " + q], system_instruction=SCREEN_PROMPT).strip()


# ------------------------------------------------------------------ clipboard
def get_clipboard():
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetClipboardData.restype = ctypes.c_void_p
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [ctypes.c_void_p]
    k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    for _ in range(5):
        if u.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return ""
    try:
        h = u.GetClipboardData(13)          # Unicode text
        if not h:
            return ""
        p = k.GlobalLock(h)
        try:
            return ctypes.wstring_at(p) if p else ""
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def clipboard_answer(ask, client, kind, lang):
    text = get_clipboard().strip()
    if not text:
        return "You have not copied any text yet. Select some text and copy it first."
    if kind == "read":
        return text[:600] + (" ... and more." if len(text) > 600 else "")
    text = text[:6000]
    task = {"summary": "Summarise this in two or three short sentences:",
            "translate": f"Translate this into {lang}. Give only the translation:",
            "explain": "Explain this simply, like to a beginner, in a few short sentences:"}[kind]
    return ask(client, [task + "\n\n" + text], system_instruction=CLIP_PROMPT).strip()


# ------------------------------------------------------------------ focus timer
class Focus:
    def __init__(self):
        self.end = 0.0
        self.minutes = 0
        self.token = 0

    def active(self):
        return self.end > time.time()

    def left_text(self):
        s = int(self.end - time.time())
        if s <= 0:
            return "No focus session is running."
        m, s = divmod(s, 60)
        return f"{m} minutes and {s} seconds of focus left." if m else f"{s} seconds of focus left."

    def start(self, minutes, speak, beep=None, on_message=None):
        self.token += 1
        my = self.token
        self.minutes, self.end = minutes, time.time() + minutes * 60

        def run():
            while time.time() < self.end:
                if self.token != my:
                    return
                time.sleep(1)
            if self.token != my:
                return
            self.end = 0.0
            if beep:
                beep()
            msg = (f"Focus done! You worked for {minutes} minutes. Take a five minute break: "
                   "stand up, drink water, rest your eyes.")
            if on_message:
                on_message(msg)
            speak(msg)
            t_end = time.time() + 5 * 60
            while time.time() < t_end:
                if self.token != my:
                    return
                time.sleep(1)
            if self.token == my:
                msg = "Break over. Say focus mode when you are ready for the next round."
                if on_message:
                    on_message(msg)
                speak(msg)

        threading.Thread(target=run, daemon=True).start()
        return (f"Focus mode for {minutes} minutes. I will stay quiet and tell you when it is time for a break. "
                "Say stop focus to end it.")

    def stop(self):
        was = self.active()
        self.token += 1
        self.end = 0.0
        return "Focus stopped. Good work." if was else "No focus session is running."


FOCUS = Focus()
