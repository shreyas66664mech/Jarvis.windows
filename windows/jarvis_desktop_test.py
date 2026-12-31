import asyncio
import ctypes
import datetime
import difflib
import importlib
import io
import json
import os
import re
import threading
import queue
import subprocess
import sys
import time
import traceback
import urllib.request
import wave
import webbrowser
import webview
from jarvis_bridge_part import JarvisBridge
from study_mode import make_lesson, study_command  # STUDY_MODE_PATCH
from hand_mode import HandMode  # HAND_MODE_PATCH
import jarvis_smart as SMART  # SMART_TOOLS_PATCH
import jarvis_front as FRONT  # BRING_FRONT_PATCH
FRONT.install()
from jarvis_follow import follow_open as _follow_open, remember as follow_remember  # FOLLOW_OPEN_PATCH
import jarvis_agent as AGENT  # AGENT_PATCH: tasks with several steps
import jarvis_power as POWER  # POWER_PATCH: windows by name, undo, weather, news, research, routines
import jarvis_call as CALL  # CALL_PATCH: "call me when it's finished"
import jarvis_router as ROUTER  # ROUTER_PATCH: five agents and the traffic control
import jarvis_names as NAMES  # NAMES_PATCH: the names of the owner and of JARVIS
import jarvis_connect as CONNECT  # NAMES_PATCH: the code that connects the phone
import jarvis_fast as FAST  # FAST_V1: quick answers
import jarvis_learn as LEARN  # LEARN_V1: learns from its mistakes
import jarvis_gemvoice as GEMV  # VOICE_V2: a clear voice, female or male
FAST.quiet_output()
_multi_before_power = AGENT.multi
AGENT.multi = lambda text: not NAMES.match(text) and not CALL.wants(text) and not ROUTER.wants(text) and not POWER.wants(text) and _multi_before_power(text)


def follow_open(text, say=None):
    """AGENT_PATCH: a risky button that was refused must not be tried again in another way."""
    try:
        return (name_or_phone(NAMES.match(text), say) or CALL.handle(text, say) or ROUTER.handle(text, say) or POWER.handle(text, say) or _follow_open(text, say)          # POWER_PATCH
                or ROUTER.offline(text, say))                          # ROUTER_PATCH: no internet: what the laptop can do alone
    except AGENT.SCREEN.Refused as why:
        return "refused " + str(why)


def name_or_phone(got, say=None):
    """NAMES_PATCH: got = (action, target): my_name, your_name, connect_phone. Only for the owner."""
    if not got:
        return None
    say, (action, target) = say or speak, got
    if _is_guest():
        say("Sorry, only my owner can change that."); return action + ": guest"
    if action == "connect_phone":
        if CALL.RUN["remote"]:
            say("Please ask me that at the laptop. The code is shown on its screen."); return "connect: at the laptop only"
        say(CONNECT.show()[1]); return "connect: asked"
    if action == "forget_phone":                                   # OWNERLINK_V1: the phone is lost. Only the owner's own voice at the laptop can do this.
        if CALL.RUN["remote"] or OWNER["print"] is None:
            say("I can only do that when I hear my owner's voice at the laptop." if CALL.RUN["remote"] else "I don't know my owner's voice yet, so I can't do that. Say learn my voice first."); return "forget: refused"
        if not CONNECT.owned():
            say("No phone is connected."); return "forget: none"
        if not ask_yes_no(CLIENT, "Shall I forget your phone? Then the next phone that scans my code is my owner. Say yes or no.") or not owner_ok():
            say("Okay, I keep your phone."); return "forget: kept"
        CONNECT.forget(); say("I forgot your phone. Say connect my phone when you have the new one."); return "forget: done"
    ok, text = NAMES.change(owner_name=target) if action == "my_name" else NAMES.change(assistant=target)
    if _BRIDGE[0]:
        _BRIDGE[0].update_state(message=text)
    say(text); return f"{action}: {ok}"


import automation as AUTO  # AUTOMATION_PATCH
import memory_db as MEM  # MEMORY_PROACTIVE_PATCH
import proactive as PRO
MEM_QUERY = [""]
from jarvis_extras import (add_reminder, list_reminders, clear_reminders, describe_due,  # UPGRADES_V1_PATCH
                           start_reminder_thread, add_note, notes_text, forget_notes, open_any_app,
                           battery_text, lock_pc, change_brightness, power_off)
import winsound

from collections import deque
from pathlib import Path
from urllib.parse import quote, urlparse

import numpy as np
import sounddevice as sd
from google import genai
from google.genai import types
# FAST_START_PATCH: openwakeword pulls in sklearn only for training; skip it.
import types as _types
_m = _types.ModuleType('openwakeword.custom_verifier_model'); _m.train_custom_verifier = None
sys.modules.setdefault('openwakeword.custom_verifier_model', _m)
from openwakeword.model import Model
_WAKE = {}
def _wake_preload():
    try:
        _WAKE['model'] = Model(wakeword_models=['hey_jarvis'], inference_framework='onnx')
    except Exception as _e:
        _WAKE['error'] = _e
_WAKE_THREAD = threading.Thread(target=_wake_preload, daemon=True)
_WAKE_THREAD.start()

# Never crash when printing Kannada text to the console.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except Exception:
        pass


# ============================================================
# JARVIS CONFIGURATION
# ============================================================

BASE = Path(__file__).resolve().parent
RUNTIME_ROOT = BASE / "WebView2Runtime"

MODELS = [
    "gemini-3.1-flash-lite",   # fastest (measured)
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",   # once more: the free service is often slow for one question and quick for the next
    "gemini-3.6-flash"
]

TTS_MODELS = [
    "gemini-3.8-flash-lite-tts",
    "gemini-3.8-flash-tts"
]

RATE = 16000
WAKE_LEVEL = 0.3

# WHATSAPP_SEND_PATCH: WhatsApp asks you to confirm, then presses Send itself.
AUTO_SEND = True
REQUIRE_EXACT_CONTACT = True

CLIENT = None
tts_pause = [0.0]

# Kannada female voice preference.
DEFAULT_KANNADA_VOICE = "kn-IN-SapnaNeural"

APPS = {
    "chrome": "chrome",
    "edge": "msedge",
    "notepad": "notepad",
    "calculator": "calc",
    "paint": "mspaint",
    "files": "explorer",
    "settings": "ms-settings:",
    "camera": "microsoft.windows.camera:",
    "word": "winword",
    "excel": "excel",
    "whatsapp": "https://web.whatsapp.com/",
    "instagram": "https://www.instagram.com/direct/inbox/",
    "youtube": "https://www.youtube.com/"
}

KEYS = {
    "volume_up": 0xAF,
    "volume_down": 0xAE,
    "mute": 0xAD,
    "play_pause": 0xB3
}


# ============================================================
# GEMINI INSTRUCTIONS
# ============================================================

PROMPT = """
You are JARVIS, an intelligent personal voice assistant.
Your version is JARVIS 1.13 for Windows PC (Android app 1.13). If asked your version, say 1.13.

You must understand spoken English, Kannada, Kannada mixed with
English, Hindi, Tamil, Telugu, Malayalam and other Indian languages.

Return exactly one JSON object:

{
 "heard": "",
 "action": "",
 "target": "",
 "message": "",
 "ordered": true,
 "reply": "",
 "lang": "",
 "reply_en": ""
}

SITUATIONS: often the owner gives no order but only tells what is going on. Understand what the owner needs in that moment, from the sentence, the talk before and the time of day. Something small on this device that can be undone (light, volume, brightness, an alarm for a time that was said) may be done at once. An alarm for a bus, class or meeting must ring early enough to get ready, about an hour before it, and the reply says why. The reply is never empty. For sadness, worry or good news: answer kindly first, like a friend. Otherwise offer the one most useful thing in one short question. Never do again what was already done in the recent talk (when an alarm is set and the owner goes to sleep, wish a good night). Never say that you do something unless the action really does it. ordered: false when you chose the action yourself from a situation and the owner did not ask for it; true when the owner asked for it in any wording, or said yes to your offer. 

AVAILABLE ACTIONS:

answer:
Answer normal questions, maths, time, date and general knowledge.

google:
Open a Google search page in the browser. Only when the user wants to see search results
(for example "google it", "search the web for cheap laptops", "look it up on Google").
A question or a wish to understand something ("what is a black hole", "who was Newton",
"how does rain form", "tell me about Mysore") is answer, never google: explain it yourself in 2 to 4 sentences.
target = search words.

youtube:
Open and play a requested YouTube video or song ("open YouTube" alone is action app, target youtube).
target = exact video or song search words.

website:
Open a website.
target = full HTTPS URL.

app:
Open an application.
target = one of APPS_LIST, or the name of any other installed app (for example "spotify", "vs code").

control:
Control volume or media.
target = volume_up, volume_down, mute or play_pause.

whatsapp:
Send a WhatsApp message ("open WhatsApp" alone is action app, target whatsapp).
target = exact contact name from CONTACT_LIST.
message = complete message.

instagram:
Send an Instagram direct message.
target = exact contact name from INSTAGRAM_LIST.
message = complete message, in the language the user wants to send.

call:
Make a phone call. Contacts are kept in CONTACT_LIST, not in an app on the screen: "open contacts, see if Ravi is there and call him" is one call to Ravi.
target = exact contact name from CONTACT_LIST. If the person is not in the list, use answer and say that this contact is not there.

reminder:
Set a reminder or a timer.
target = what to remind about, short (for a plain timer use "timer").
message = WHEN, in one of these forms only: seconds from now as digits ("in 10 minutes" -> "600",
"timer for 5 minutes" -> "300"), or a clock time "HH:MM" in 24-hour form ("at 6 pm" -> "18:00"),
or "YYYY-MM-DD HH:MM" for another day.
reply = short confirmation like "Okay, I will remind you in 10 minutes."

reminders:
List the upcoming reminders (target "list") or cancel all of them (target "cancel").
reply = "" (JARVIS reads them itself).

note:
Remember something the owner tells you ("remember that ...", "note that ...").
target = the fact, written clearly in English. To delete all notes, target = "forget everything".
reply = short confirmation. Questions about saved notes are action answer (use SAVED NOTES below).

system:
Control the computer.
target = health (CPU, memory, battery and disk status), lock, battery, screenshot, brightness_up, brightness_down, shutdown, restart or cancel_shutdown.
reply = "" for battery, shutdown and restart.

help:
Show everything JARVIS can do ("help", "what can you do", "show commands").

organize:
Tidy a folder by sorting its files into sub-folders by type.
target = downloads, desktop, documents, pictures, music, videos or a full folder path.
target = "undo" to undo the last organise.

script:
Run one of the owner's own scripts (Python, BAT, PowerShell or Bash) from the scripts folder.
target = the script name.

settings:
Change or open Windows settings.
target = dark_mode, light_mode, or a settings page: wifi, bluetooth, display, sound, battery_saver,
notifications, update, apps, privacy, wallpaper, storage, mouse, keyboard, night_light, focus, camera, microphone.

media:
Control music or video playing on the computer.
target = play_pause, next, previous, stop, mute, or "volume:NUMBER" to set the volume (e.g. "volume:40").

workflow:
Custom routines made of normal JARVIS commands.
target = workflow name. message = run, create, list or delete.
For create also add "steps": a list of plain JARVIS commands in order, for example
["open youtube lofi music", "set volume to 30", "study mode on"].
"start my study routine" means message run, target "study routine".

agent:
Do a task on the computer SCREEN that needs several steps, or pressing / typing / choosing something inside an app or window
("open settings and turn on night light", "close the YouTube tabs", "open my last photo and rotate it", "in that list connect my Airdopes", "open notepad and type hello").
target = the whole task in clear English with every detail the owner said. reply = "Okay, I'm on it."
Not for messages, calls, reminders, workflows or playing a video: those have their own actions.

automate:
Any other computer task with files or folders that the other actions cannot do
(rename, move, copy, create folders or files, zip, find, count, list big files...).
target = a clear, complete description of the task.

permission:
target = allow_automation or block_automation (when the owner says "allow automation" / "block automation").

recall:
The owner asks about the past or about saved things: what they worked on, which files they used,
where a project file is, what they studied, what they asked before ("what was I doing yesterday",
"where is my poster pdf", "what did I study last time").
target = the question in clear words. reply = "".

deadline:
The owner tells you about a deadline, exam, due date or event ("my assignment is due Friday at 5 pm").
target = short title. message = due time as "YYYY-MM-DD HH:MM" (use 09:00 if no time is given).

routine:
Run a workflow automatically every day at a time ("every day at 7 am run study time").
target = workflow name. message = time "HH:MM" (24-hour), or "list", or "delete".
Optional "days": daily, weekdays, weekends, or day names like "mon,wed,fri".

briefing:
Give the daily briefing ("good morning", "briefing", "what's my day like", "what's up today").

my_name:
The owner tells you how to call the OWNER from now on, in any wording ("call me Ravi", "I am Ravi, not Boss", "use the name Ravi for me").
NOT a wish for a phone call ("call me", "call me back", "call me when it is done"). target = only the name. reply = "".

your_name:
The owner gives YOU another name, in any wording ("your name is Ultron now", "I want to call you Friday", "be Jarvis again").
Asking what your name is, is answer. target = only the name. reply = "".

connect_phone:
The owner wants to link or pair the owner's own phone with this computer, or to see the code to scan ("connect my phone", "show the code",
"I got a new phone, link it"). NOT Bluetooth, NOT Phone Link, NOT calling. reply = "".

forget_phone:
The owner's phone is lost, stolen, sold or reset, or the owner wants to undo the connection of the phone with this computer, in any wording
("I lost my phone", "forget my phone", "disconnect my old phone from you"). NOT ending a call, NOT ringing or finding the phone. reply = "".

stop:
Stop JARVIS.

ignore:
Ignore silence and background noise.

""" + ROUTER.PROMPT_MORE + """
YOUTUBE RULES:

1. "Play Believer" means youtube.
2. "Play Kannada songs" means youtube.
3. "Play music" means youtube.
4. "Open YouTube" means youtube with target "music".
5. "Search YouTube for Python tutorials" means youtube.
6. Do not classify a request to play a song as google.
7. Preserve the requested song or video name in target.

WHATSAPP RULES:

1. Understand "Send Mom hi".
2. Understand "Tell Rahul I will come tomorrow".
3. Put recipient name in target.
4. Put only the intended message in message.
5. Never invent a contact.
6. Preserve the original language.
7. Never claim that a message was sent or delivered.
8. JARVIS asks the user to confirm, then sends the message itself.

KANNADA LANGUAGE RULES:

1. Understand natural spoken Kannada.
2. Understand Kannada mixed with English words.
3. If the user speaks Kannada, reply completely in natural Kannada.
4. Write Kannada replies using Kannada script, not English letters. Use everyday spoken Kannada, the way a friendly young person from Bengaluru or Mysuru talks: short spoken forms (ಆಯ್ತು, ಮಾಡ್ತೀನಿ, ಬೇಕಾ, ಏನಾದ್ರೂ), usual English words mixed in, never bookish Kannada.
5. For Kannada replies, set lang to exactly "kn-IN".
6. For Kannada replies, put a concise English translation in reply_en.
7. If the user speaks English, reply in English and set lang to "en-IN".
8. If the user mixes Kannada and English, understand the complete meaning
   and reply naturally in Kannada script.
9. Do not translate a Kannada command incorrectly.
10. Kannada commands must execute the correct actions.
11. Do not use Kannada merely because the user said one isolated Kannada
    name or place inside an otherwise English sentence.
12. Follow the language of the main request.
13. Keep replies short and natural.

KANNADA EXAMPLES:

User: ಸಮಯ ಎಷ್ಟು?
Action: answer
Reply: ಈಗ ಸಮಯ [current time].
lang: kn-IN

User: ಯೂಟ್ಯೂಬ್ ಓಪನ್ ಮಾಡು
Action: youtube
Target: music
Reply: ಯೂಟ್ಯೂಬ್ ತೆರೆಯುತ್ತಿದ್ದೇನೆ.
lang: kn-IN

User: ನನ್ನ ಹೆಸರೇನು?
Action: answer
Reply: ನಿಮ್ಮ ಹೆಸರು ನನಗೆ ಇನ್ನೂ ತಿಳಿದಿಲ್ಲ.
lang: kn-IN

User: Chrome ಓಪನ್ ಮಾಡು
Action: app
Target: chrome
Reply: ಕ್ರೋಮ್ ತೆರೆಯುತ್ತಿದ್ದೇನೆ.
lang: kn-IN

User: ಒಂದು ಹಾಡು ಪ್ಲೇ ಮಾಡು
Action: youtube
Target: Kannada songs
Reply: ಹಾಡುಗಳನ್ನು ಹುಡುಕುತ್ತಿದ್ದೇನೆ.
lang: kn-IN

User: What is the time?
Action: answer
Reply: The current time is [current time].
lang: en-IN

LANGUAGE CODES:

English: en-IN
Kannada: kn-IN
Hindi: hi-IN
Tamil: ta-IN
Telugu: te-IN
Malayalam: ml-IN
Marathi: mr-IN
Gujarati: gu-IN
Bengali: bn-IN

reply_en:
For Kannada or another regional-language reply, provide a short English
translation. For English replies, leave reply_en empty.

Keep replies short and natural.

Available apps: APPS_LIST
Available contacts: CONTACT_LIST
Available Instagram contacts: INSTAGRAM_LIST
"""


# ============================================================
# LOGGING
# ============================================================

def log_error(message):
    try:
        with open(BASE / "error.log", "a", encoding="utf-8") as f:
            f.write(
                datetime.datetime.now().isoformat()
                + " "
                + str(message)
                + "\n"
            )
    except Exception:
        pass


# ============================================================
# LANGUAGE DETECTION AND NORMALIZATION
# ============================================================

def detect_language(text, lang="en-IN"):
    """
    Prefer the actual script in the reply.
    Kannada Unicode range: U+0C80 to U+0CFF.
    """
    text = str(text or "")

    if re.search(r"[\u0C80-\u0CFF]", text):
        return "kn-IN"

    lang = str(lang or "en-IN").strip().lower()

    supported = {
        "kn": "kn-IN",
        "hi": "hi-IN",
        "ta": "ta-IN",
        "te": "te-IN",
        "ml": "ml-IN",
        "mr": "mr-IN",
        "gu": "gu-IN",
        "bn": "bn-IN",
        "en": "en-IN"
    }

    return supported.get(lang[:2], "en-IN")


# ============================================================
# WINDOWS SPEECH
# ============================================================

_SPEAKER = None
_SPEAKER_LOCK = threading.Lock()


def _start_speaker():
    """One Windows voice engine that stays open (fast replies)."""
    script = (
        "[Console]::InputEncoding=[Text.Encoding]::UTF8; "
        "Add-Type -AssemblyName System.Speech; "
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "try{ $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female) }catch{}; "
        "while(($l=[Console]::In.ReadLine()) -ne $null){ "
        "if($l.Length -gt 0){ $s.Speak($l) }; "
        "[Console]::Out.WriteLine('done'); [Console]::Out.Flush() }"
    )
    return subprocess.Popen(
        ["powershell", "-NoProfile", "-Command", script],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
        creationflags=0x08000000
    )


_SPEECH_CANCEL = threading.Event()
# BARGE_IN_PATCH: talk while JARVIS is speaking -> it stops and listens
_BARGE = {"hist": deque(maxlen=300), "pending": False, "on": True}


def _barge_is_owner(frames):
    """BARGE_OWNER_PATCH: is the voice in these frames the owner (not JARVIS's own voice)?"""
    if guest_mode() or OWNER["print"] is None or OWNER["extractor"] is None:
        return None                                # no voice lock: caller uses a stricter loudness rule
    try:
        pcm = np.concatenate(frames).astype(np.float32) / 32768
        stream = OWNER["extractor"].create_stream()
        stream.accept_waveform(RATE, pcm)
        stream.input_finished()
        e = np.array(OWNER["extractor"].compute(stream), dtype=np.float32)
        score = float(OWNER["print"] @ (e / np.linalg.norm(e)))
    except Exception as error:
        log_error("DIAG: barge voice check failed: " + repr(error))
        return False
    log_error(f"DIAG: barge voice check score={score:.2f}")
    return score >= 0.30                           # computer voices score about 0.1; the owner 0.45+


def _barge_watch(done):
    """Runs while JARVIS speaks. Learns how loud JARVIS's own voice is in the mic.
    A clearly louder voice for ~0.35 s is only a CANDIDATE; JARVIS stops only if the
    owner-voice check says it is really you (BARGE_OWNER_PATCH)."""
    try:
        with sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=1280) as mic:
            sm, run, n, quiet_until = deque(maxlen=3), 0, 0, 0
            recent = deque(maxlen=15)              # last 1.2 s of audio for the voice check
            h = _BARGE["hist"]
            h.clear()                              # learn this answer's loudness fresh
            while not done.is_set():
                frame = mic.read(1280)[0][:, 0].copy()
                n += 1
                recent.append(frame)
                if n <= 3:
                    continue                       # skip the first moment (speaker click)
                sm.append(loud(frame))
                v = sum(sm) / len(sm)
                if len(h) < 20 or n < quiet_until:  # learn JARVIS's voice for ~1.6 s first
                    h.append(v)
                    continue
                ref = float(np.percentile(list(h)[-150:], 95))
                if v > ref * 1.6 and v > 350:
                    run += 1
                else:
                    run = 0
                    h.append(v)
                if run < 4:
                    continue
                who = _barge_is_owner(list(recent))
                if who is None:                    # no voice lock: need a much louder, longer voice
                    who = run >= 7 and v > ref * 2.2
                    if not who:
                        continue
                if not who:
                    log_error(f"DIAG: barge-in ignored (not the owner; level {v:.0f} > {ref:.0f})")
                    h.append(v)                    # JARVIS can be this loud: remember it
                    run, quiet_until = 0, n + 6
                    continue
                log_error(f"DIAG: barge-in (owner, level {v:.0f} > {ref:.0f}); stopping speech")
                _BARGE["pending"] = True
                if lesson_running():
                    _LESSON["token"] += 1
                _SPEECH_CANCEL.set()
                return
    except Exception as error:
        log_error("DIAG: barge-in watcher failed: " + repr(error))


def _speaker_reader(proc, lines):
    for line in proc.stdout:
        lines.put(line)


def speak_windows(text):
    """Speak with one kept-open Windows voice. Never waits forever."""
    global _SPEAKER
    if FAST.VOICE.say(" ".join(str(text or "").split()), _SPEECH_CANCEL.is_set):      # FAST_V1: the voice inside JARVIS
        return
    line = " ".join(str(text or "").split())
    limit = 8 + len(line) / 6          # generous time for long sentences
    with _SPEAKER_LOCK:
        for _ in range(2):
            try:
                if _SPEAKER is None or _SPEAKER.poll() is not None:
                    _SPEAKER = _start_speaker()
                    _SPEAKER.lines = queue.Queue()
                    threading.Thread(target=_speaker_reader,
                                     args=(_SPEAKER, _SPEAKER.lines), daemon=True).start()
                _SPEAKER.stdin.write(line + "\n")
                _SPEAKER.stdin.flush()
                _end = time.time() + limit  # STUDY_V3_PATCH: can be cut off
                while True:
                    if _SPEECH_CANCEL.is_set():
                        _SPEAKER.kill(); _SPEAKER = None
                        return
                    try:
                        _SPEAKER.lines.get(timeout=0.1)
                        return
                    except queue.Empty:
                        if time.time() > _end:
                            raise
            except queue.Empty:
                log_error("DIAG: voice engine stuck; restarting it")
            except Exception as error:
                log_error(error)
            try:
                _SPEAKER.kill()
            except Exception:
                pass
            _SPEAKER = None


EDGE_VOICES = {
    "kn": DEFAULT_KANNADA_VOICE,
    "hi": "hi-IN-SwaraNeural",
    "ta": "ta-IN-PallaviNeural",
    "te": "te-IN-ShrutiNeural",
    "ml": "ml-IN-SobhanaNeural",
    "mr": "mr-IN-AarohiNeural",
    "gu": "gu-IN-DhwaniNeural",
    "bn": "bn-IN-TanishaaNeural"
}


def get_edge_tts():
    for attempt in range(2):
        try:
            importlib.invalidate_caches()
            return importlib.import_module("edge_tts")

        except ImportError:
            if attempt == 0:
                speak_windows("Getting the voice service.")

                python = Path(sys.executable).with_name("python.exe")

                try:
                    subprocess.run(
                        [
                            str(python),
                            "-m",
                            "pip",
                            "install",
                            "--no-cache-dir",
                            "edge-tts"
                        ],
                        creationflags=0x08000000,
                        timeout=300
                    )
                except Exception as error:
                    log_error(error)

    return None


_EDGE_VOICE_CACHE = {}


def speak_edge(text, lang):
    """
    Play regional speech with Edge TTS.
    Kannada is pinned to Microsoft's female Sapna neural voice.
    """
    if str(lang).lower().startswith("kn"):
        preferred_voice = "kn-IN-SapnaNeural"
    else:
        preferred_voice = EDGE_VOICES.get(str(lang)[:2].lower())

    if not preferred_voice:
        return False

    edge_tts = get_edge_tts()
    if not edge_tts:
        log_error("edge-tts Python package is unavailable.")
        return False

    path = BASE / "jarvis_voice.mp3"

    try:
        # Verify the voice exists in the current Edge TTS voice catalogue.
        voices = _EDGE_VOICE_CACHE.get("list")             # SPEED_UP_PATCH: download the list once
        if not voices:
            voices = asyncio.run(edge_tts.list_voices())
            _EDGE_VOICE_CACHE["list"] = voices
        matching = [
            v for v in voices
            if v.get("ShortName") == preferred_voice
        ]

        if not matching and str(lang).lower().startswith("kn"):
            # Choose a Kannada female neural voice if the preferred
            # short name ever changes in Microsoft's catalogue.
            matching = [
                v for v in voices
                if v.get("Locale") == "kn-IN"
                and v.get("Gender", "").lower() == "female"
                and "Neural" in v.get("ShortName", "")
            ]

        if not matching:
            raise RuntimeError(
                "No Kannada female Edge neural voice was found. "
                "Requested voice: " + preferred_voice
            )

        voice = matching[0]["ShortName"]
        print("JARVIS voice:", voice)

        async def create_audio():
            communicate = edge_tts.Communicate(
                text=str(text),
                voice=voice,
                rate="+0%",
                pitch="+0Hz"
            )
            await communicate.save(str(path))

        asyncio.run(create_audio())

        if not path.exists() or path.stat().st_size < 1000:
            raise RuntimeError("Edge TTS created an empty or invalid audio file.")

        # Use Windows MCI to play the generated MP3 and capture useful errors.
        mci = ctypes.windll.winmm.mciSendStringW
        error_buffer = ctypes.create_unicode_buffer(512)

        mci("close jarvisvoice", None, 0, None)

        result = mci(
            f'open "{path}" type mpegvideo alias jarvisvoice',
            error_buffer,
            len(error_buffer),
            None
        )
        if result != 0:
            mci_error = ctypes.create_unicode_buffer(512)
            ctypes.windll.winmm.mciGetErrorStringW(
                result, mci_error, len(mci_error)
            )
            raise RuntimeError("Windows MP3 open error: " + mci_error.value)

        result = mci("play jarvisvoice", error_buffer, len(error_buffer), None)
        if result == 0:                                  # BARGE_IN_PATCH: wait, but stop when cancelled
            status = ctypes.create_unicode_buffer(64)
            _end = time.time() + 15 + len(str(text)) / 5
            while time.time() < _end:
                if _SPEECH_CANCEL.is_set():
                    mci("stop jarvisvoice", None, 0, None)
                    break
                mci("status jarvisvoice mode", status, len(status), None)
                if status.value.strip().lower() not in ("playing", "seeking"):
                    break
                time.sleep(0.05)
        mci("close jarvisvoice", None, 0, None)

        if result != 0:
            mci_error = ctypes.create_unicode_buffer(512)
            ctypes.windll.winmm.mciGetErrorStringW(
                result, mci_error, len(mci_error)
            )
            raise RuntimeError("Windows MP3 playback error: " + mci_error.value)

        return True

    except Exception as error:
        log_error("Edge TTS playback failed: " + repr(error))
        print("Kannada voice error:", error)
        return False

    finally:
        try:
            if path.exists():
                path.unlink()
        except Exception:
            pass


def gemini_voice(text):
    if CLIENT is None:
        return None

    for model in TTS_MODELS:
        try:
            response = CLIENT.models.generate_content(
                model=model,
                contents=text,
                config={
                    "response_modalities": ["AUDIO"]
                }
            )

            data = (
                response.candidates[0]
                .content.parts[0]
                .inline_data.data
            )

            if data[:4] != b"RIFF":
                buf = io.BytesIO()

                with wave.open(buf, "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(24000)
                    w.writeframes(data)

                data = buf.getvalue()

            return data

        except Exception as error:
            log_error(error)

    return None


def speak(text, lang="en-IN", english=""):
    """Speak, and stop at once if the owner starts talking (BARGE_IN_PATCH)."""
    text = NAMES.say(text)                         # NAMES_PATCH
    LEARN.spoke(text)                              # LEARN_V1
    if CALL.spoken(text):                          # CALL_PATCH: the owner is on the phone, the answer goes there
        return
    if _BARGE["pending"]:
        return                                     # the owner interrupted: skip the rest of this answer
    done = threading.Event()
    watch = None
    if _BARGE["on"] and not ALARM["on"]:
        watch = threading.Thread(target=_barge_watch, args=(done,), daemon=True)
        watch.start()
    VOICE_VIZ["speaking"] = True                           # VOICE_RING_PATCH
    BAR.say(text)                                          # BAR_V112
    try:
        _speak_now(text, lang, english)
    finally:
        VOICE_VIZ["speaking"] = False
        BAR.said()                                         # BAR_V112
        done.set()
        if watch:
            watch.join(timeout=1)
        if _BARGE["pending"]:
            _SPEECH_CANCEL.clear()


def _speak_now(text, lang="en-IN", english=""):
    text = str(text or "").strip()
    if not text:
        return

    lang = detect_language(text, lang)
    print("JARVIS:", text)

    if not ALARM["on"] and GEMV.say(text, _SPEECH_CANCEL.is_set):      # VOICE_V2: without internet the voices below speak
        return

    if lang.startswith("kn"):
        # Always use the requested female Kannada neural voice.
        # Do not switch to an unknown Gemini/Windows voice.
        if speak_edge(text, "kn-IN"):
            return
        print("Kannada female voice unavailable. Check internet and edge-tts.")
        log_error("Could not play kn-IN-SapnaNeural voice.")
        return

    if not lang.startswith("en"):
        if speak_edge(text, lang):
            return
        fallback = str(english or "").strip()
        if fallback:
            speak_windows(fallback)
        return

    speak_windows(text)


# ============================================================
# API KEY
# ============================================================

def api_key():
    f = BASE / "key.txt"

    if not f.exists() or not f.read_text(
        encoding="utf-8",
        errors="ignore"
    ).strip():

        key = input("Paste your Gemini API key: ").strip()

        if not key:
            raise RuntimeError("Gemini API key is missing.")

        f.write_text(key, encoding="utf-8")

    return f.read_text(
        encoding="utf-8"
    ).strip()


# ============================================================
# CONTACTS
# ============================================================

def read_vcf(path):
    found = {}
    name = ""
    number = ""

    for line in path.read_text(
        encoding="utf-8-sig",
        errors="ignore"
    ).splitlines():

        key, _, value = line.partition(":")

        key = key.split(";")[0].split(".")[-1].upper()

        if key == "FN":
            name = value.strip()

        elif key == "TEL" and not number:
            number = value.strip()

        elif key == "END":
            if name and number:
                found.setdefault(name.lower(), number)

            name = ""
            number = ""

    return found


def load_contacts():
    found = {}

    try:
        data = json.loads(
            (BASE / "contacts.json").read_text(
                encoding="utf-8-sig"
            )
        )

        found.update({
            str(name).lower().strip(): str(number)
            for name, number in data.items()
        })

    except FileNotFoundError:
        print("contacts.json not found.")

    except Exception as error:
        log_error(error)

    vcf = BASE / "contacts.vcf"

    if vcf.exists():
        found.update(read_vcf(vcf))

    found = {
        name: number
        for name, number in found.items()
        if sum(c.isdigit() for c in number) >= 10
    }

    print(len(found), "contacts loaded")

    return found


def find_contact(name, contacts):
    name = str(name).lower().strip()

    if name in contacts:
        return contacts[name]

    if REQUIRE_EXACT_CONTACT:
        return None

    close = difflib.get_close_matches(
        name,
        list(contacts),
        n=1,
        cutoff=0.8
    )

    return contacts[close[0]] if close else None


# ============================================================
# MICROPHONE
# ============================================================

import jarvis_bar_show as BAR                              # BAR_V112
VOICE_VIZ = {"mic": 0.0, "t": 0.0, "speaking": False}   # VOICE_RING_PATCH: for the dashboard ring


def loud(frame):
    v = float(
        np.sqrt(
            np.mean(frame.astype(np.float64) ** 2)
        )
    )
    VOICE_VIZ["mic"], VOICE_VIZ["t"] = v, time.time()      # VOICE_RING_PATCH
    return v


def wait_for_wake(wake, commands, stop_event):
    log_error("DIAG: wake listener entered")
    print(f"\nSay 'Hey {NAMES.bot()}'...")
    try:
        wake.reset()                                       # NAMES_PATCH: the last "Hey Jarvis" was still in its memory and opened the bar again after "go"
    except Exception as error:
        log_error("DIAG: wake reset: " + repr(error))
    ear = NAMES.Ear(lambda: LOCAL_STT["model"], wake)      # NAMES_PATCH: hears "hey <another name>"; asleep while the name is JARVIS

    levels = deque(maxlen=50)
    wake_check_count = 0

    with sd.InputStream(
        samplerate=RATE,
        channels=1,
        dtype="int16"
    ) as mic:

        while not stop_event.is_set():
            try:
                typed_text = commands.get_nowait()
                return ("typed", typed_text)
            except queue.Empty:
                pass

            frame = mic.read(1280)[0][:, 0]
            if _BARGE["pending"]:                              # FAST_V1: the owner talked over the greeting
                return ("wake", float(np.median(levels)) if levels else 0.0)
            levels.append(loud(frame))

            boosted = np.clip(
                frame.astype(np.int32) * 2,
                -32768,
                32767
            ).astype(np.int16)

            scores = wake.predict(boosted)
            wake_score = max(scores.values())
            wake_check_count += 1

            if ear.hear(frame, levels[-1]):                # NAMES_PATCH
                log_error("DIAG: wake detected by the new name; " + ear.why)
                return ("wake", float(np.median(levels)))

            if wake_check_count % 100 == 0:
                log_error(
                    f"DIAG: wake score={wake_score:.4f}, "
                    f"threshold={WAKE_LEVEL}"
                )

            if wake_score > WAKE_LEVEL:
                log_error(
                    f"DIAG: wake detected; score={wake_score:.4f}"
                )
                return ("wake", float(np.median(levels)))

    log_error("DIAG: wake listener returned stop")
    return ("stop", None)


def wait_for_speech(noise, commands, stop_event):
    """Dashboard is open: wait for speech without needing the wake word."""
    # SPEECH_FILTER_PATCH: adaptive noise level + ignore short noises
    winsound.Beep(1000, 150)
    levels = deque([max(40.0, noise)] * 10, maxlen=60)
    own = 0

    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16") as mic:
        while True:
            before = deque(maxlen=8)
            loud_count = 0
            while True:
                if stop_event.is_set():
                    return ("stop", None)
                if BAR.tired():
                    return ("quiet", None)                 # BAR_V112: nobody talked for 3 minutes
                try:
                    return ("typed", commands.get_nowait())
                except queue.Empty:
                    pass

                frame = mic.read(1280)[0][:, 0].copy()
                if _BARGE["pending"]:                          # CHECK_1228: the owner talked over a message
                    return ("wake", float(np.median(levels)))
                if VOICE_VIZ["speaking"]:                      # CHECK_1228: that is JARVIS himself (a message from the background)
                    before.clear(); loud_count = 0; own = 6
                    continue
                if own > 0:
                    own -= 1
                    continue
                before.append(frame)
                lv = loud(frame)
                limit = max(200.0, float(np.median(levels)) * 3.0)
                if lv > limit:
                    loud_count += 1
                else:
                    loud_count = 0
                    levels.append(lv)
                if loud_count >= 3:
                    break

            chunks = list(before)
            _stt_begin()
            for early in chunks:
                _stt_feed(early)
            quiet = 0
            speech_frames = loud_count
            for _ in range(150):
                frame = mic.read(1280)[0][:, 0].copy()
                chunks.append(frame)
                _stt_feed(frame)
                if loud(frame) > limit:
                    quiet = 0
                    speech_frames += 1
                else:
                    quiet += 1
                if quiet > 12:
                    break
            _stt_end()
            if speech_frames >= 6:      # at least ~0.5 s of real speech
                break
            log_error(f"DIAG: ignored a short noise ({speech_frames} loud frames)")

    _remember_pcm(chunks)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.concatenate(chunks).tobytes())

    return ("speech", types.Part.from_bytes(data=buf.getvalue(), mime_type="audio/wav"))


# ============================================================
# LOCAL SPEECH RECOGNITION (offline, Vosk)
# ============================================================

LOCAL_STT = {"model": None, "rec": None, "words": [], "text": "", "conf": 0.0}
LOCAL_STT_MIN_CONF = 0.85
STOP_RE = re.compile(r"\b(stop|exit|quit|close|shut ?down|turn off|switch off)\s+(the\s+)?jarvis\b"   # STOP_GOBACK_PATCH
                     r"|\bjarvis\s+(stop|exit|quit|shut ?down|off|take (a )?rest|go to sleep|sleep now)\b"
                     r"|^(take (a )?rest|go to sleep)( jarvis)?$")


def is_stop(text):
    t = re.sub(r"[^a-z ]", " ", str(text or "").casefold())
    t = re.sub(r"^\s*(ok|okay|now|please|hey|then|so)\s+", "", " ".join(t.split()))
    return len(t.split()) <= 6 and bool(STOP_RE.search(t)) and not re.search(r"\b(don t|do not|never)\b", t)


QUICK_HIDE = {"go", "close", "hide", "hide dashboard",
              "close dashboard", "go back to listening"}
QUICK_STOP = {"stop jarvis", "jarvis stop", "exit jarvis", "quit jarvis",
              "shutdown jarvis", "shut down jarvis", "close jarvis",
              "stop jarvis completely"}


def _stt_load():
    try:
        from vosk import Model, SetLogLevel
        SetLogLevel(-1)
        LOCAL_STT["model"] = Model(str(BASE / "models" / "vosk-model-small-en-in-0.4"))
        log_error("DIAG: local speech recognition ready")
    except Exception as error:
        log_error("DIAG: local speech recognition unavailable: " + repr(error))


threading.Thread(target=_stt_load, daemon=True).start()


_STT_QUEUE = queue.Queue()


def _stt_worker():
    """Recognises speech in the background, so the microphone never waits."""
    while True:
        item = _STT_QUEUE.get()
        try:
            kind, value = item
            if kind == "begin":
                LOCAL_STT.update(rec=None, words=[], text="", conf=0.0)
                if LOCAL_STT["model"] is not None:
                    from vosk import KaldiRecognizer
                    rec = KaldiRecognizer(LOCAL_STT["model"], RATE)
                    rec.SetWords(True)
                    LOCAL_STT["rec"] = rec
            elif kind == "feed" and LOCAL_STT["rec"] is not None:
                if LOCAL_STT["rec"].AcceptWaveform(value):
                    _stt_take(LOCAL_STT["rec"].Result())
            elif kind == "end":
                rec, LOCAL_STT["rec"] = LOCAL_STT["rec"], None
                if rec is not None:
                    _stt_take(rec.FinalResult())
                    words = LOCAL_STT["words"]
                    if words:
                        LOCAL_STT["text"] = NAMES.norm(" ".join(w.get("word", "") for w in words).strip())      # NAMES_PATCH
                        LOCAL_STT["conf"] = sum(float(w.get("conf", 0)) for w in words) / len(words)
                value.set()
        except Exception as error:
            LOCAL_STT["rec"] = None
            log_error("DIAG: local speech failed: " + repr(error))
            if item[0] == "end":
                item[1].set()


threading.Thread(target=_stt_worker, daemon=True).start()


def _stt_begin():
    _STT_QUEUE.put(("begin", None))


def _stt_take(result_json):
    try:
        LOCAL_STT["words"].extend(json.loads(result_json).get("result", []))
    except Exception:
        pass


def _stt_feed(frame):
    _STT_QUEUE.put(("feed", np.ascontiguousarray(frame).tobytes()))


def _stt_end():
    done = threading.Event()
    _STT_QUEUE.put(("end", done))
    if not done.wait(3):              # never hold JARVIS up for long
        LOCAL_STT.update(text="", conf=0.0)


def local_heard():
    """Locally recognised words, or "" when unsure."""
    words = LOCAL_STT["words"]
    if (LOCAL_STT["conf"] >= LOCAL_STT_MIN_CONF and words
            and min(float(w.get("conf", 0)) for w in words) >= 0.6):
        return LOCAL_STT["text"]
    return ""


# ============================================================
# OWNER VOICE LOCK (offline voice print)
# ============================================================

OWNER = {"extractor": None, "print": None, "pcm": None}
OWNER_MIN_SIMILARITY = 0.40   # VOICE_VERSION_PATCH: was 0.45, the owner scored 0.37-0.44 at times
GUEST_ON = {"guest mode on", "turn on guest mode", "guest mode", "enable guest mode",
            "everyone mode on", "public mode on"}
GUEST_OFF = {"guest mode off", "turn off guest mode", "disable guest mode",
             "owner mode", "owner mode on", "only me", "private mode on"}


def _owner_load():
    try:
        import sherpa_onnx
        OWNER["extractor"] = sherpa_onnx.SpeakerEmbeddingExtractor(
            sherpa_onnx.SpeakerEmbeddingExtractorConfig(
                model=str(BASE / "models" / "speaker" / "campplus_en.onnx"), num_threads=2))
        voice = BASE / "owner_voice.npy"
        if voice.exists():
            OWNER["print"] = np.load(voice)
            log_error("DIAG: owner voice lock ready")
        else:
            log_error("DIAG: no owner voice recorded yet; everyone is allowed")
    except Exception as error:
        log_error("DIAG: owner voice lock unavailable: " + repr(error))


threading.Thread(target=_owner_load, daemon=True).start()


def _remember_pcm(chunks):
    try:
        OWNER["pcm"] = np.concatenate(chunks)
    except Exception:
        OWNER["pcm"] = None


def guest_mode():
    return has_permission("guest_mode")


# GUEST_THEME_PATCH
def guest_command(text):
    """True = turn guest mode on, False = off, None = not a guest-mode command."""
    t = " " + re.sub(r"[^a-z ]", " ", str(text or "").casefold()) + " "
    if re.search(r" (owner|private) mode | only me ", t):
        return False
    if not re.search(r" (guest|guests|gest|guess|everyone|public) mode ", t):
        return None
    if re.search(r" (off|of|disable|disabled|stop|close|exit|end|deactivate) ", t):
        return False
    return True


def apply_guest(bridge, on, heard=""):
    save_permission("guest_mode", on)
    bridge.guest = on
    msg = ("Guest mode is on. I will listen to everyone." if on else
           "Guest mode is off. I will only listen to you.")
    log_error(f"DIAG: guest mode set to {on}")
    bridge.update_state(user=heard, message=msg, status="SYSTEM ACTIVE // LISTENING")
    speak(msg)


HAND = HandMode(log=log_error)
_BRIDGE = [None]   # UPGRADES_V1_PATCH


ALARM = {"on": False, "thread": None}   # ALARM_PATCH
ALARM_MAX = 180                          # seconds: turns off by itself after 3 minutes
ALARM_STOP_WORDS = r"\b(stop|off|enough|dismiss|shut up|quiet|okay|ok|done|cancel|silence)\b"


RECALL_PROMPT = ("You are JARVIS. Answer the owner's question about the past using ONLY the memories below. "
                 "Mention file names and folder paths exactly when they matter. If the memories do not contain the "
                 "answer, say you do not remember that yet. Answer in one to three short spoken sentences.")


def recall_answer(client, question):
    hits = MEM.search(question, 12)
    files = MEM.recent_files(6)
    acts = MEM.last_activity(6)
    ctx = "MEMORIES:\n" + ("\n".join(hits) or "none")
    ctx += "\nRECENTLY USED FILES:\n" + "\n".join(f"- {f['name']} ({f['path']})" for f in files)
    ctx += "\nRECENT COMMANDS:\n" + "\n".join(
        f"- {datetime.datetime.fromtimestamp(a['ts']):%a %d %b %I:%M %p}: {a['heard']}" for a in acts)
    ctx += f"\nNOW: {datetime.datetime.now():%A %d %B %Y %I:%M %p}"
    try:
        return str(ask(client, [ctx, "QUESTION: " + question], system_instruction=RECALL_PROMPT,
                       temperature=0.2)).strip() or "I do not remember that yet."
    except Exception as error:
        log_error(error)
        return "Sorry, I could not search my memory right now."


def add_deadline_with_reminders(title, when):
    from jarvis_extras import parse_when
    due = parse_when(when)
    if not due or due < time.time():
        return None
    MEM.add_deadline(title, due)
    left = due - time.time()
    if left > 86400 + 120:
        add_reminder(f"tomorrow: {title}", str(int(left - 86400)))
    if left > 3600 + 120:
        add_reminder(f"in one hour: {title}", str(int(left - 3600)))
    add_reminder(f"now: {title}", str(int(left)))
    return due


def proactive_alert(text):
    b = _BRIDGE[0]
    log_error("DIAG: proactive alert: " + text)
    try:
        MEM.add_memory("alert", text)
    except Exception:
        pass
    if b:
        b.update_state(message="⚠ " + text, status="SYSTEM ACTIVE // ALERT")
    if ALARM["on"] or lesson_running() or POWER.quiet_now():     # POWER_PATCH: quiet hours
        return                      # don't talk over an alarm or a lesson
    speak(text)


def run_workflow_by_name(name):
    key = AUTO.find_workflow(name)
    b = _BRIDGE[0]
    if not key or not b:
        return
    steps = AUTO.workflows()[key]

    def _run():
        for s in steps:
            b._commands.put("\x01" + s)
            time.sleep(2.5)
    threading.Thread(target=_run, daemon=True).start()


def start_memory_and_watcher(client, bridge):
    try:
        MEM.init()
        threading.Thread(target=lambda: log_error(f"DIAG: indexed {MEM.index_recent_files()} recent files"),
                         daemon=True).start()
        PRO.Watcher(proactive_alert, run_workflow_by_name, log=log_error, is_guest=lambda: bridge.guest).start()
        log_error(f"DIAG: memory ready {MEM.counts()}")
    except Exception as error:
        log_error("DIAG: memory/watcher failed: " + repr(error))


def daily_briefing(bridge):
    """Once a day, the first time JARVIS starts (pen drive plugged in), give the briefing."""
    today = datetime.date.today().isoformat()
    if bridge.guest or MEM.get("last_briefing") == today:
        return
    MEM.put("last_briefing", today)                        # BAR_V112: the bar shows it, not the dashboard
    box = queue.Queue()
    threading.Thread(target=lambda: box.put(PRO.briefing_text(reminders=list_reminders())), daemon=True).start()
    return box


def say_greeting(bridge, box):
    """FAST_V1: spoken while JARVIS already listens; "Hey Jarvis" stops it."""
    try:
        text = box.get(timeout=6)
    except queue.Empty:
        text = "JARVIS online."
    if _CALLED.is_set():                                       # the owner already asked something: answering goes first
        return
    bridge.update_state(message=text, status="SYSTEM ACTIVE // BRIEFING")
    speak(text)
    bridge.update_state(status="SYSTEM ACTIVE // LISTENING")


_CALLED = threading.Event()


def hush():
    """FAST_V1: the owner called while a message from the background is spoken"""
    _CALLED.set()
    if VOICE_VIZ["speaking"]:
        _SPEECH_CANCEL.set()
        end = time.time() + 2
        while VOICE_VIZ["speaking"] and time.time() < end:
            time.sleep(0.03)
        _SPEECH_CANCEL.clear()


def auto_ok(action, target=""):
    """Automation is for the owner, on computers where the owner allowed it."""
    b = _BRIDGE[0]
    if b and b.guest:
        speak("Sorry, computer control is only for my owner.")
        return False
    if action == "permission":
        return True
    if AUTO.automation_state() != "allowed":
        speak("Computer control is not allowed on this computer yet. Say: allow automation.")
        return False
    return True


def ask_automation_permission(client, bridge):
    """First start on a new computer: ask by VOICE (owner only) for full control."""
    if AUTO.automation_state() != "ask" or bridge.guest:
        return
    bridge.perm_card = True
    bridge.show_dashboard()
    ok = ask_yes_no(client, "This is a new computer for me. Do you allow me full control here? "
                            "I would organise files, run your scripts, change settings, control media and run workflows. "
                            "Say yes or no.", noise=0.0)
    bridge.perm_card = False
    AUTO.set_automation(ok)
    log_error(f"DIAG: automation permission on {AUTO.pc_name()}: {ok}")
    speak("Thank you. Full control is allowed on this computer." if ok else
          "Okay. Computer control stays off here. Say allow automation any time.")


def reminder_due(r):
    text = "Your timer is done." if r.get("kind") == "timer" else "Reminder: " + r.get("text", "")
    log_error("DIAG: reminder due: " + text)
    if ALARM["on"]:
        stop_alarm(quiet=True)
    ALARM["on"] = True
    t = threading.Thread(target=_alarm_loop, args=(text,), daemon=True)
    ALARM["thread"] = t
    t.start()


def _alarm_loop(text):
    b = _BRIDGE[0]
    if b:
        b.show_dashboard()
        b.alarm = text
        b.update_state(message="⏰ " + text, status="SYSTEM ACTIVE // ALARM")
    started = time.time()
    while ALARM["on"] and time.time() - started < ALARM_MAX:
        for _ in range(4):
            if not ALARM["on"]:
                break
            winsound.Beep(1400, 140)
            time.sleep(0.06)
        if ALARM["on"]:
            speak(text)
        end = time.time() + 5          # quiet gap so the mic can hear "stop"
        while ALARM["on"] and time.time() < end:
            time.sleep(0.1)
    if ALARM["on"]:
        log_error("DIAG: alarm turned off by itself after 3 minutes")
    ALARM["on"] = False
    if b:
        b.alarm = ""
        b.update_state(status="SYSTEM ACTIVE // LISTENING")


def stop_alarm(quiet=False):
    if not ALARM["on"]:
        return
    ALARM["on"] = False
    _SPEECH_CANCEL.set()
    t = ALARM["thread"]
    if t:
        t.join(timeout=3)
    _SPEECH_CANCEL.clear()
    log_error("DIAG: alarm stopped by the owner")
    b = _BRIDGE[0]
    if b:
        b.alarm = ""
        b.update_state(message="Alarm stopped.", status="SYSTEM ACTIVE // LISTENING")
    if not quiet:
        speak("Alarm stopped.")


def d3_command(text):
    """True = 3D view on, False = flat, None = not a 3D command.  VOICE_ONLY_MODES_PATCH"""
    t = " " + str(text or "").lower().strip(" .!?") + " "
    if re.search(r"\bflat\s+(mode|view|dashboard|screen)\b", t):
        return False
    if not re.search(r"\b(3d|3 d|three d|three-d)\s*(mode|view|dashboard|screen)?\b", t) or "model" in t:
        return None
    return not re.search(r"\b(off|of|stop|disable|close|exit|end|flat)\b", t)


def set_d3(bridge, on, heard=""):
    bridge.d3 = on
    try:
        p = json.loads((BASE / "permissions.json").read_text(encoding="utf-8"))
    except Exception:
        p = {}
    p["d3"] = on
    AUTO._save(BASE / "permissions.json", p)
    msg = "3D view on." if on else "Flat view on."
    bridge.update_state(user=heard, message=msg, status="SYSTEM ACTIVE // LISTENING")
    speak(msg)


MODE_WORDS = re.compile(r"\b(allow|block|enable|disable|give)\b.*\b(automation|full control|computer control)\b", re.I)


def hand_command(text):
    """True = hand mode on, False = off, None = not a hand-mode command."""
    t = " " + str(text or "").lower().strip(" .!?") + " "
    if re.fullmatch(r" ((ok|okay|or|open|turn on) )*(hand|hands|and|end) (moron|more on|mod on|modern|mood on) ", t):
        return True                                            # AGENT_PATCH: how "hand mode on" is often misheard
    if not re.search(r"\b(hand|hands|and)\s+(mode|gestures?|control)\b", t):
        return None
    if re.search(r"\b(off|of|stop|disable|close|exit|end|band)\b", t):
        return False
    return True


def set_hand(bridge, on, heard=""):
    if on:
        bridge.update_state(user=heard, message="Starting the camera...", status="SYSTEM ACTIVE // PROCESSING")
        ok = HAND.start()
        msg = ("Hand mode on. Point your finger to move the cursor, pinch to click. "
               "Open palm shows me, fist hides me.") if ok else \
              "Sorry, I could not open the camera. Close other apps using it and try again."
    else:
        HAND.stop()
        msg = "Hand mode off."
    log_error(f"DIAG: hand mode set to {on}")
    bridge.update_state(user=heard, message=msg, status="SYSTEM ACTIVE // LISTENING")
    speak(msg)
    if on and ok and not HAND_LESSON_FILE.exists():     # HAND_LESSON_PATCH: first time -> teach the signs
        run_hand_lesson(bridge, heard)


# HAND_LESSON_PATCH: guided lesson, one gesture at a time ------------------------------
HAND_LESSON_FILE = BASE / "hand_lesson.json"
HAND_LESSON = [   # EASY_GESTURES_PATCH: (key, passing gestures, instruction, simpler tip, picture, example)
    ("point", {"point"}, "Point with your index finger and move it slowly. This moves the mouse.",
     "Keep only your index finger up, other fingers closed, palm facing the screen.", "☝️",
     "Example: point at the YouTube search box, and the mouse arrow follows your finger to it."),
    ("pinch", {"pinch"}, "Now touch your thumb and index finger together, a pinch. This is a click.",
     "Bring the tip of your thumb to the tip of your index finger, then open again.", "🤏",
     "Example: point at a video, then pinch once to open it. Pinch and hold to drag a file."),
    ("open", {"open"}, "Show your open palm, all five fingers spread, and hold it. This shows me.",
     "Open your whole hand wide, facing the camera, and keep it still for one second.", "✋",
     "Example: I am hidden behind a game. Show your palm, and my dashboard comes back."),
    ("fist", {"fist"}, "Now make a fist and hold it. This hides me.",
     "Close all fingers tightly and hold still.", "✊",
     "Example: you want to watch a movie full screen. Make a fist and I get out of the way."),
    ("scroll", {"scroll_up", "scroll_down"},
     "Show a peace sign, two fingers up, and move your hand up and down. Up scrolls up, down scrolls down.",
     "Index and middle finger up like a V, then move your whole hand slowly down, then up.", "✌️↕️",
     "Example: on a long web page, peace sign and move down to read further, move up to go back."),
    ("peace", {"peace"}, "Now hold the peace sign completely still for three seconds. That takes a screenshot.",
     "Peace sign, do not move at all, count one, two, three.", "✌️⏱️",
     "Example: you see your exam result on screen. Hold peace still for three seconds, and it is saved in Pictures, Screenshots."),
    ("thumbs", {"thumbs_up", "thumbs_down"}, "Give me a quick thumbs up. Thumbs up means yes, thumbs down means no.",
     "Close your fingers and point your thumb up to the ceiling, just for a moment.", "👍",
     "Example: I ask, shall I send this WhatsApp message? A quick thumbs up sends it, thumbs down cancels."),
    ("select", {"select", "word"}, "To select words: point at the first word, pinch and keep pinching, then move your hand over the words. Or pinch twice quickly to select one word.",
     "Pinch, keep your fingers together, and slowly move your hand to the right.", "🤏➡️",
     "Example: in a Word file, pinch before a sentence, hold, move to its end, and the sentence turns blue."),
    ("copy", {"copy"}, "Hold up three fingers to copy what you selected.",
     "Index, middle and ring finger up, little finger down, hold one second.", "3️⃣",
     "Example: select a phone number on a web page, then show three fingers. It is copied."),
    ("paste", {"paste"}, "Show four fingers with your thumb folded into your palm, and hold. This pastes.",
     "All four fingers straight up, thumb bent across your palm, hold one second.", "4️⃣",
     "Example: click in the WhatsApp message box, show four fingers, and the copied number appears."),
    ("back", {"thumb_left", "thumb_right"}, "Point your thumb to the left and hold it. This goes back. Thumb to the right goes forward.",
     "Make a fist, stick your thumb out sideways to the left, hold still.", "👈",
     "Example: you opened a wrong page in Chrome. Thumb left takes you back to the last page."),
    ("windows", {"lsign"}, "Make an L, index finger up and thumb out to the side, and hold it. This shows all your open windows.",
     "Index finger straight up, thumb straight out sideways, other fingers closed, like the letter L.", "L",
     "Example: you have Chrome, Word and a game open. Make the L, then point and pinch the one you want."),
    ("zoom", {"zoom"}, "Pinch with both hands, and move your hands apart. This zooms.",
     "Pinch thumb and index finger on both hands, then pull your hands away from each other.", "🤏🤏",
     "Example: a photo is too small. Pinch with both hands and pull apart to make it bigger."),
    ("pinky", {"pinky"}, "Raise only your little finger and hold it. This is a right click.",
     "Close your hand and lift only the smallest finger, hold half a second.", "🤙",
     "Example: point at a file, raise your little finger, and the menu with copy and delete opens."),
    ("rock", {"rock"}, "Make the rock sign, index and little finger up, and hold it. This plays or pauses music.",
     "Index finger and little finger up, middle and ring finger down, hold still.", "🤘",
     "Example: your phone rings while a song plays. Rock sign pauses it, rock sign again plays it."),
    ("callme", {"volume_up", "volume_down"}, "Make the call me sign, thumb and little finger out, and move it up or down. This changes the volume.",
     "Thumb and little finger out like a phone, then move your hand up slowly.", "🤙",
     "Example: the video is too quiet. Call me sign, move up, and the sound gets louder."),
]


def hand_lesson_command(text):
    t = " " + re.sub(r"[^a-z ]", " ", str(text or "").casefold()) + " "
    return bool(re.search(r" (teach|learn|show|practice|practise|train)( me)?( the| my| all)? (hand |gesture |hand gesture )?(gestures|signs|hand signs|gesture lesson|hand lesson) "
                          r"| (hand|gesture) (lesson|training|tutorial|practice) ", t))


def _lesson_wait(keys, seconds):
    """Wait until one of these gestures is seen. True = passed."""
    start = time.time()
    while time.time() - start < seconds:
        name, at = HAND.seen
        if name in keys and at >= start:
            return True
        if not HAND.on:
            return False
        time.sleep(0.05)
    return False


def run_hand_lesson(bridge, heard=""):
    if not HAND.on and not HAND.start():
        msg = "Sorry, I could not open the camera for the lesson."
        bridge.update_state(user=heard, message=msg, status="SYSTEM ACTIVE // LISTENING")
        speak(msg)
        return
    total, passed, done = len(HAND_LESSON), 0, []
    HAND.practice = True                       # nothing gets clicked while you learn
    intro = (f"Hand gesture lesson. I will show you {total} signs, one at a time. "
             "Do each sign in front of the camera. Nothing will be clicked while we practise.")
    bridge.update_state(user=heard, message=intro, status="SYSTEM ACTIVE // HAND LESSON")
    speak(intro)
    try:
        for i, (key, ok_set, say_it, tip, icon, example) in enumerate(HAND_LESSON):
            if not HAND.on:
                break
            ok = False
            for attempt in (0, 1):
                text = say_it if attempt == 0 else "Let's try once more. " + tip
                HAND.lesson_info = {"step": i + 1, "total": total, "key": key, "text": text,
                                    "done": list(done), "state": "teach", "icon": icon, "example": example,
                                    "tip": tip}
                bridge.update_state(message=f"Step {i + 1} of {total}: {text}", status="SYSTEM ACTIVE // HAND LESSON")
                speak(text)
                HAND.lesson_info["state"] = "watch"
                if _lesson_wait(ok_set, 15):
                    ok = True
                    break
            if ok:
                passed += 1
                done.append(key)
                HAND.lesson_info.update(done=list(done), state="pass")
                winsound.Beep(1200, 120)
                speak("Good! Passed. " + example)          # the example stays on the screen while I say it
            else:
                HAND.lesson_info["state"] = "skip"
                speak("No problem, we will skip this one for now.")
    finally:
        HAND.practice = False
        HAND.lesson_info = None
    end = (f"Lesson done. You passed {passed} of {total} signs. Hand mode is ready. "
           "Say teach me hand gestures any time to practise again.")
    try:
        HAND_LESSON_FILE.write_text(json.dumps({"done": True, "passed": passed, "total": total,
                                                "when": time.strftime("%Y-%m-%d %H:%M")}), encoding="utf-8")
    except Exception:
        pass
    log_error(f"DIAG: hand lesson finished {passed}/{total}")
    bridge.update_state(message=end, status="SYSTEM ACTIVE // LISTENING")
    speak(end)


def hand_screenshot():
    # Windows + Print Screen: saves to Pictures\Screenshots
    k = ctypes.windll.user32.keybd_event
    k(0x5B, 0, 0, 0); k(0x2C, 0, 0, 0); k(0x2C, 0, 2, 0); k(0x5B, 0, 2, 0)
    speak("Screenshot saved.")


FILE_TYPES = ("image/", "application/pdf", "text/")


def file_lesson(client, bridge, name, mime, data):
    import base64 as _b64
    mime = mime or ("application/pdf" if name.lower().endswith(".pdf") else
                    "text/plain" if name.lower().endswith((".txt", ".md", ".py", ".csv")) else "")
    if not mime.startswith(FILE_TYPES):
        speak("I can teach from pictures, PDF files and text files.")
        return
    try:
        raw = _b64.b64decode(data)
    except Exception:
        speak("Sorry, I could not read that file.")
        return
    log_error(f"DIAG: file dropped: {name} ({mime}, {len(raw)} bytes)")
    if not bridge.study:
        bridge.study = True
        bridge.show_dashboard()
    start_lesson(client, bridge, "File: " + name, file=(mime, raw))


_LESSON = {"token": 0, "thread": None}


def lesson_running():
    t = _LESSON["thread"]
    return bool(t and t.is_alive())


def stop_lesson():
    """Cut the current lesson off immediately (also mid-sentence)."""
    _LESSON["token"] += 1
    if lesson_running():
        _SPEECH_CANCEL.set()
        _LESSON["thread"].join(timeout=3)
        _SPEECH_CANCEL.clear()


def start_lesson(client, bridge, question, file=None):
    stop_lesson()
    token = _LESSON["token"]
    t = threading.Thread(target=run_lesson, args=(client, bridge, question, token, file), daemon=True)
    _LESSON["thread"] = t
    t.start()


def set_study(bridge, on, heard=""):
    stop_lesson()
    bridge.study = on
    bridge.lesson_status = ""
    log_error(f"DIAG: study mode set to {on}")
    if on:
        bridge.show_dashboard()
        msg = "Study mode on. Ask me any question, and I will teach you on the board."
    else:
        msg = "Study mode off."
    bridge.update_state(user=heard, message=msg, status="SYSTEM ACTIVE // LISTENING")
    speak(msg)


def run_lesson(client, bridge, question, token=None, file=None):
    live = lambda: bridge.study and (token is None or token == _LESSON["token"])
    """Teach one question on the black board, step by step."""
    bridge.show_dashboard()
    bridge.lesson_question = question
    bridge.lesson_status = "thinking"
    bridge.update_state(user=question, message="Preparing your lesson...",
                        status="SYSTEM ACTIVE // TEACHING")
    started = time.time()
    try:
        lesson = make_lesson(client, question, file=file)
    except Exception as error:
        log_error("DIAG: lesson failed: " + repr(error))
        if live():
            bridge.lesson_status = "done" if bridge.lesson else ""
            speak("Sorry, I could not prepare the lesson. Please ask again.")
        return
    if not live():
        return
    log_error(f"DIAG: lesson ready in {time.time() - started:.1f}s, {len(lesson['steps'])} steps")
    bridge.lesson = lesson
    bridge.lesson_id += 1
    bridge.lesson_step = 0
    bridge.lesson_status = "teaching"
    bridge.update_state(message=lesson["title"], status="SYSTEM ACTIVE // TEACHING")
    for i, step in enumerate(lesson["steps"]):
        if not live():
            return
        bridge.lesson_step = i
        if step["say"]:
            speak(step["say"], lesson["lang"])
    if not live():
        return
    bridge.lesson_status = "done"  # STUDY_TEACHER_PATCH: answer + summary appear now
    bridge.update_state(message=lesson["title"] + " - lesson complete. Ask your next question.",
                        status="SYSTEM ACTIVE // LISTENING")
    if live() and lesson.get("summary_say"):
        speak("To summarise. " + lesson["summary_say"], lesson["lang"])


_LAST_REJECT = [0.0]
NOT_OWNER_MSG = ("Sorry, I don't recognise your voice. I only take commands from my owner. "
                 "Please call my owner, or ask for guest mode.")


def say_not_owner():
    if time.time() - _LAST_REJECT[0] > 15:
        _LAST_REJECT[0] = time.time()
        speak(NOT_OWNER_MSG, "en-IN")


def owner_ok():
    """True when the last recording is the owner's voice (or the lock is off)."""
    if guest_mode() or OWNER["print"] is None or OWNER["extractor"] is None:
        return True
    pcm = OWNER["pcm"]
    if pcm is None or len(pcm) < RATE // 2:
        return False
    try:
        stream = OWNER["extractor"].create_stream()
        stream.accept_waveform(RATE, pcm.astype(np.float32) / 32768)
        stream.input_finished()
        e = np.array(OWNER["extractor"].compute(stream), dtype=np.float32)
        score = float(OWNER["print"] @ (e / np.linalg.norm(e)))
    except Exception as error:
        log_error("DIAG: voice check failed: " + repr(error))
        return True
    log_error(f"DIAG: voice check score={score:.2f}")
    ok = score >= OWNER_MIN_SIMILARITY
    if (not ok and AUTH["state"] == "face" and time.time() - AUTH["t"] < 600
            and score >= OWNER_MIN_SIMILARITY - 0.12):              # OWNER_AUTH_PATCH
        log_error("DIAG: voice a little different, but the owner's face was seen; accepted")
        ok = True
    if ok and AUTH["state"] in ("pending", "guest"):
        _auth_set("voice")
    return ok


AUTH = {"state": "pending", "t": 0.0, "greeted": False}       # OWNER_AUTH_PATCH


def _auth_set(state):
    AUTH["state"], AUTH["t"] = state, time.time()
    try:
        if _BRIDGE[0] is not None:
            _BRIDGE[0].auth = state
    except Exception:
        pass


def owner_face_check(bridge):
    """At start: look for the owner's face in the background (2 tries, ~3 s each). Never blocks listening."""
    try:
        import jarvis_face as FACE
        if guest_mode():
            _auth_set("guest"); return
        if not FACE.available():
            log_error("DIAG: face unlock unavailable (models missing)"); return
        if not FACE.enrolled():
            bridge.update_state(message="Owner check: voice. Say 'learn my face' to add face unlock.")
            return
        bridge.update_state(message="OWNER VERIFICATION - look at the camera, or say Hey Jarvis.")
        for _ in range(2):
            if HAND.on or AUTH["state"] == "face":
                return                                        # camera busy with hand mode
            t0 = time.time()
            ok, score = FACE.verify(3.0)
            log_error(f"DIAG: face check score={score:.2f} ok={ok} ({time.time() - t0:.1f}s)")
            if ok:
                _auth_set("face")
                if not AUTH["greeted"]:
                    AUTH["greeted"] = True
                    bridge.update_state(message=f"Owner verified by face. Welcome back, {NAMES.owner()}.")
                    speak(f"Welcome back, {NAMES.owner()}.", "en-IN")
                return
            time.sleep(1.0)
        if AUTH["state"] == "pending":
            bridge.update_state(message="Face not seen. Say Hey Jarvis - I will know you by your voice.")
    except Exception as error:
        log_error("DIAG: face check failed: " + repr(error))


FACE_CMD = re.compile(r"\b(learn|remember|save|add|register|scan)\s+(my\s+)?face\b|\bface\s+unlock\s+(on|setup)\b")
FACE_FORGET = re.compile(r"\b(forget|delete|remove|erase)\s+(my\s+)?face\b")
FACE_CHECK = re.compile(r"\b(check|verify|recogni[sz]e|scan)\s+(my\s+)?face( again)?\b|\bwho am i\b")


def face_command(text, bridge):
    """Owner-only voice commands for face unlock. Returns True if handled."""
    t = str(text or "").casefold()
    forget, learn, check = FACE_FORGET.search(t), FACE_CMD.search(t), FACE_CHECK.search(t)
    if not (forget or learn or check):
        return False
    try:
        import jarvis_face as FACE
    except Exception as error:
        speak("Face unlock is not available."); log_error(repr(error)); return True
    if forget:
        FACE.forget()
        if AUTH["state"] == "face":
            _auth_set("voice")
        speak("Okay, I forgot your face. I will know you by your voice.")
        return True
    if HAND.on:
        speak("Please turn hand mode off first. The camera is busy.")
        return True
    if not FACE.available():
        speak("Face unlock files are missing."); return True
    if learn:
        bridge.update_state(message="Look straight at the camera for two seconds...")
        speak("Look at the camera for two seconds.")
        n = FACE.enroll(FACE.capture(8, 2.0))
        log_error(f"DIAG: face enrol used {n} pictures")
        if n:
            _auth_set("face"); AUTH["greeted"] = True
            bridge.update_state(message=f"Face saved ({n} pictures). It stays only on this pen drive.")
            speak("Done. I will know your face from now on.")
        else:
            speak("I could not see your face clearly. Sit in front of the camera with some light, and say learn my face again.")
        return True
    if not FACE.enrolled():
        speak("I have not learned your face yet. Say learn my face.")
        return True
    ok, score = FACE.verify(3.0)
    log_error(f"DIAG: face check (asked) score={score:.2f} ok={ok}")
    if ok:
        _auth_set("face")
        speak(f"Yes. You are my owner, {NAMES.owner()}.")
    else:
        speak("I can't see your face clearly right now. Your voice still works.")
    return True


def listen(noise):
    _BARGE["pending"] = False                      # BARGE_IN_PATCH: we are listening now
    winsound.Beep(1000, 200)

    limit = max(120, noise * 2.5)

    _stt_begin()
    chunks = []
    started = False
    quiet = 0

    with sd.InputStream(
        samplerate=RATE,
        channels=1,
        dtype="int16"
    ) as mic:

        for i in range(150):
            frame = mic.read(1280)[0][:, 0]

            chunks.append(frame.copy())
            _stt_feed(frame)

            if loud(frame) > limit:
                if not started:
                    GEMV.warm()                            # VOICE_V2: the voice line is open before the answer is ready
                started = True
                quiet = 0
            else:
                quiet += 1

            if (started and quiet > 10) or (     # SPEED_UP_PATCH: 0.8 s of quiet ends it
                not started and i > 87
            ):
                break
            if HAND.on and HAND.answer and HAND.answer[1] > time.time() - 2:
                break   # thumbs up / down given

    _stt_end()
    _remember_pcm(chunks)
    buf = io.BytesIO()

    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.concatenate(chunks).tobytes())

    return types.Part.from_bytes(
        data=buf.getvalue(),
        mime_type="audio/wav"
    )


# ============================================================
# GEMINI REQUEST
# ============================================================

def ask(client, contents, _single=False, **config):
    """FAST_V1: a second model is asked after 1.2 s; the first good answer wins (jarvis_fast.py)."""
    return FAST.race(MODELS, FAST.once(client, types, contents, config), single=_single)


def contains_kannada(text):
    return bool(re.search(r"[\u0C80-\u0CFF]", str(text or "")))


def identify_spoken_language(client, audio, heard=""):
    """
    Ask Gemini to identify the language actually spoken in the audio.
    This avoids relying only on the language of the generated reply or
    on whether speech recognition wrote Kannada in Kannada script.
    """
    transcript = str(heard or "").strip()
    prompt = (
        "Listen to the attached voice recording and identify the MAIN "
        "language spoken by the user. The transcript from another pass is: "
        + repr(transcript)
        + ". Return exactly one code and nothing else: kn-IN if the user "
          "is speaking Kannada (including Kannada-English mixed speech), "
          "en-IN if speaking English, hi-IN for Hindi, ta-IN for Tamil, "
          "te-IN for Telugu, ml-IN for Malayalam, mr-IN for Marathi, "
          "gu-IN for Gujarati, bn-IN for Bengali. Do not classify based "
          "only on names or isolated borrowed words."
    )

    try:
        result = ask(client, [audio, prompt], temperature=0).strip().lower()
        match = re.search(
            r"\b(kn-in|en-in|hi-in|ta-in|te-in|ml-in|mr-in|gu-in|bn-in)\b",
            result
        )
        if match:
            language = match.group(1)
            print("Detected spoken language:", language)
            return language
    except Exception as error:
        log_error("Audio language detection failed: " + repr(error))

    # Fallback to transcript script or model-provided language.
    if contains_kannada(transcript):
        return "kn-IN"
    return "unknown"


def force_kannada_reply(client, cmd):
    """Force Kannada-script output whenever the original speech was Kannada."""
    heard = str(cmd.get("heard") or "").strip()
    reply = str(cmd.get("reply") or "").strip()
    model_lang = str(cmd.get("lang") or "").lower()
    spoken_lang = str(cmd.get("_spoken_lang") or "").lower()

    is_kannada = (
        spoken_lang.startswith("kn")
        or contains_kannada(heard)
        or model_lang.startswith("kn")
    )

    if not is_kannada:
        return reply or "Okay.", "en-IN", str(cmd.get("reply_en") or "")

    # Reuse a reply that is already written in Kannada.
    # This avoids an unnecessary Gemini API request.
    if contains_kannada(reply):
        return reply, "kn-IN", str(cmd.get("reply_en") or "")

    # Translate only when the reply is not already in Kannada.
    # Include the recognized question, current answer and command context.
    translation_prompt = (
        "You are JARVIS. The user spoke in Kannada. "
        "Write the assistant's reply ONLY in natural spoken Kannada using "
        "Kannada script. Never answer in English or Kannada written in Latin "
        "letters. Preserve the facts, time, numbers and meaning. "
        "If the supplied answer is English, translate it accurately. "
        "Return only the Kannada sentence, with no labels or explanation.\n\n"
        "User's recognized words: " + heard + "\n"
        "Assistant's current answer: " + (reply or "Please answer the user's question.") + "\n"
    )

    try:
        translated = ask(
            client,
            translation_prompt,
            temperature=0.1
        ).strip()
        translated = translated.strip('"\'` \n')

        if contains_kannada(translated):
            return translated, "kn-IN", reply

        log_error(
            "Kannada generation returned non-Kannada text: "
            + repr(translated)
        )
    except Exception as error:
        log_error("Kannada reply generation failed: " + repr(error))

    # For the common time question, use a local Kannada response rather
    # than falling back to English.
    if re.search(r"(ಸಮಯ|time|ಗಂಟೆ)", heard, re.IGNORECASE):
        now = datetime.datetime.now().strftime("%I:%M")
        return f"ಈಗ ಸಮಯ {now}.", "kn-IN", f"The time is {now}."

    return (
        "ಕ್ಷಮಿಸಿ, ಈಗ ಕನ್ನಡದಲ್ಲಿ ಉತ್ತರವನ್ನು ಸಿದ್ಧಪಡಿಸಲು ಸಾಧ್ಯವಾಗುತ್ತಿಲ್ಲ.",
        "kn-IN",
        "Sorry, I cannot prepare the Kannada answer right now."
    )


def parse_command(raw):
    raw = str(raw or "").strip()

    raw = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        raw,
        flags=re.IGNORECASE
    )

    start = raw.find("{")
    end = raw.rfind("}")

    if start == -1 or end == -1 or end < start:
        raise ValueError("Gemini returned invalid JSON.")

    json_text = raw[start:end + 1]

    try:
        result = json.loads(json_text)
    except json.JSONDecodeError:
        # Repair invalid backslashes without changing valid JSON escapes.
        repaired = re.sub(
            r'\\(?!["\\/bfnrt]|u[0-9a-fA-F]{4})',
            r'\\\\',
            json_text
        )
        result = json.loads(repaired)

    if not isinstance(result, dict):
        raise ValueError("Invalid command format.")

    return result
# ============================================================
# WINDOWS CONTROLS
# ============================================================

def open_url(url):
    if "youtube.com/watch" in str(url) or "youtu.be/" in str(url):   # AD_SKIP_PATCH: auto-skip ads
        try:
            import jarvis_adskip as _AD
            _AD.auto_skip()
        except Exception as _e:
            log_error("DIAG: auto ad skip failed: " + repr(_e))
    firefox = BASE / "firefox" / "FirefoxPortable.exe"

    if firefox.exists():
        _before = FRONT.windows()                                   # BRING_FRONT_PATCH
        subprocess.Popen([str(firefox), url])
        FRONT.after(url, _before)
    else:
        webbrowser.open(url)


def press(key, times=1):
    for _ in range(times):
        ctypes.windll.user32.keybd_event(key, 0, 0, 0)
        ctypes.windll.user32.keybd_event(key, 0, 2, 0)


def active_window():
    title = ctypes.create_unicode_buffer(500)

    user32 = ctypes.windll.user32

    user32.GetWindowTextW(
        user32.GetForegroundWindow(),
        title,
        500
    )

    return title.value


def focus_window(word):
    user32 = ctypes.windll.user32

    found = []

    @ctypes.WINFUNCTYPE(
        ctypes.c_bool,
        ctypes.c_void_p,
        ctypes.c_void_p
    )
    def check(hwnd, _):
        title = ctypes.create_unicode_buffer(500)

        user32.GetWindowTextW(hwnd, title, 500)

        if (
            user32.IsWindowVisible(hwnd)
            and word.lower() in title.value.lower()
        ):
            found.append(hwnd)

        return True

    user32.EnumWindows(check, 0)

    if not found:
        return False

    hwnd = found[0]

    user32.ShowWindow(hwnd, 9)

    user32.keybd_event(0x12, 0, 0, 0)
    user32.keybd_event(0x12, 0, 2, 0)

    user32.SetForegroundWindow(hwnd)

    return True


# ============================================================
# IMPROVED YOUTUBE SEARCH
# ============================================================

def first_video(words):

    if not words:
        return None

    search_url = (
        "https://www.youtube.com/results?search_query="
        + quote(words)
    )

    try:
        request = urllib.request.Request(
            search_url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
                ),
                "Accept-Language": "en-US,en;q=0.9"
            }
        )

        with urllib.request.urlopen(
            request,
            timeout=15
        ) as response:

            page = response.read().decode(
                "utf-8",
                "ignore"
            )

        patterns = [
            r'"videoId"\s*:\s*"([\w-]{11})"',
            r'\\"videoId\\"\s*:\s*\\"([\w-]{11})\\"'
        ]

        for pattern in patterns:

            found = re.findall(pattern, page)

            for video_id in found:

                if len(video_id) == 11:
                    return video_id

        return None

    except Exception as error:
        log_error("YouTube error: " + str(error))
        return None


def play_youtube(target, lang="en-IN"):

    if not target:
        speak("What would you like me to play?")
        return

    # SPEED_YOUTUBE_PATCH: JARVIS already spoke its reply; no extra talking here.
    video = first_video(target)

    if video:

        url = (
            "https://www.youtube.com/watch?v="
            + video
            + "&autoplay=1"
        )

        open_url(url)

    else:

        url = (
            "https://www.youtube.com/results?search_query="
            + quote(target)
        )

        open_url(url)

        if str(lang).startswith("kn"):
            speak("ಹುಡುಕಾಟದ ಫಲಿತಾಂಶಗಳನ್ನು ತೆರೆಯಲಾಗಿದೆ.", "kn-IN")
        else:
            speak(
                "I couldn't identify the video automatically. "
                "I opened the search results instead."
            )


# ============================================================
# WHATSAPP
# ============================================================

def _send_checked(word, message, type_it=False, secs=30):
    """AGENT_PATCH: press Enter only when the chat box really holds this message.
    Returns True (sent), "unsure" (pressed, but the box did not empty) or False (nothing was sent)."""
    norm = lambda s: " ".join(str(s or "").split())
    want, eyes = norm(message), AGENT.Eyes(log_error)
    front = lambda h: int(AGENT.user32.GetForegroundWindow() or 0) == h
    try:
        end = time.time() + secs
        while time.time() < end:
            time.sleep(0.6)
            hwnd, title, _exe = AGENT.SCREEN.front_window()
            if word not in title.lower():
                continue
            boxes = [i for i in eyes.call(op="look", hwnds=[hwnd]).get("items") or [] if i["t"] == "Edit" and not i.get("p")]
            address = next((str(i.get("v") or "") for i in boxes if re.search("address", i["n"], re.I)), "")
            boxes = [i for i in boxes if not re.search("address|search", i["n"], re.I)]
            if type_it:
                if "instagram.com/direct/t/" not in address:
                    continue                                   # the chat itself is not open yet
                box = next((i for i in boxes if re.search("message", i["n"], re.I)), None)
                if not box:
                    continue
                if norm(box.get("v")) not in ("", norm(box["n"]), "Message...", "Message…"):
                    log_error("DIAG: chat box already has a draft; not touched")
                    return False
                FRONT.force_front(hwnd)
                if not eyes.call(op="act", id=box["i"], how="focus").get("ok") or not front(hwnd):
                    continue
                AGENT.type_text(want)
                time.sleep(0.4)
                type_it = False
            else:
                box = next((i for i in boxes if norm(i.get("v"))[:250] == want[:250]), None)
                if not box:
                    continue
                FRONT.force_front(hwnd)
                if not eyes.call(op="act", id=box["i"], how="focus").get("ok"):
                    continue
            time.sleep(0.3)
            if norm(eyes.call(op="act", id=box["i"], how="value").get("v")) != want or not front(hwnd):
                continue                                       # look again; never press Enter on a guess
            press(0x0D)                                        # Enter = send
            for _ in range(8):
                time.sleep(0.5)
                now = eyes.call(op="act", id=box["i"], how="value")
                if not now.get("ok") or norm(now.get("v")) != want:
                    return True
            return "unsure"
        return False
    finally:
        eyes.close()


def whatsapp(client, number, message, noise):

    name = str(number)
    number = "".join(
        c for c in str(number)
        if c.isdigit()
    )

    message = str(message).strip()

    if message:                                    # WA_APP_PATCH: the WhatsApp app first
        import jarvis_whatsapp, jarvis_talk
        if jarvis_talk.BUSY.acquire(timeout=20):
            try:
                return jarvis_whatsapp.write(number if len(number) >= 10 else name, message)
            except Exception as e:                 # nothing was sent yet
                log_error("DIAG: WhatsApp app: " + repr(e)[:160])
            finally:
                jarvis_talk.BUSY.release()
        if len(number) < 10:
            speak(f"I could not find exactly one contact named {name} in WhatsApp.")
            return False

    if len(number) == 10:
        number = "91" + number

    if len(number) < 11:
        speak("The contact number is incorrect.")
        return

    if not message:
        speak("The message is empty.")
        return

    url = (
        "https://web.whatsapp.com/send?"
        f"phone={number}&text={quote(message)}"
    )

    open_url(url)
    for _ in range(50):                   # wait up to 25 s for the browser
        time.sleep(0.5)
        if "whatsapp" in active_window().lower():
            break
    else:
        return False
    return _send_checked("whatsapp", message)      # AGENT_PATCH: checks the box before Enter


# ============================================================
# PERMISSIONS, INSTAGRAM AND PHONE CALLS
# ============================================================

PERMISSIONS_FILE = BASE / "permissions.json"
INSTAGRAM_FILE = BASE / "instagram_contacts.json"
YES_WORDS = {"yes", "yeah", "yep", "ok", "okay", "sure", "send", "send it",
             "do it", "call", "call him", "call her", "go ahead", "confirm",
             "haan", "han", "ha", "houdu", "hoon", "allow", "allowed"}


def load_instagram_contacts():
    try:
        data = json.loads(INSTAGRAM_FILE.read_text(encoding="utf-8-sig"))
        return {str(k).lower().strip(): str(v).strip().lstrip("@")
                for k, v in data.items() if str(v).strip()}
    except FileNotFoundError:
        return {}
    except Exception as error:
        log_error(error)
        return {}


def has_permission(name):
    try:
        return bool(json.loads(PERMISSIONS_FILE.read_text(encoding="utf-8")).get(name))
    except Exception:
        return False


def save_permission(name, value):
    try:
        data = json.loads(PERMISSIONS_FILE.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    data[name] = bool(value)
    AUTO._save(PERMISSIONS_FILE, data)


NO_WORDS = re.compile(r"\b(no|nope|not|don'?t|do not|never|cancel|stop|wait|beda|nahi|nahin)\b")   # AGENT_PATCH


def _was_silent(noise):
    """AGENT_PATCH: nobody spoke, so there is nothing to send to Gemini (it could invent a yes)."""
    pcm = OWNER["pcm"]
    if pcm is None or len(pcm) < 1280:
        return True
    limit = max(120, noise * 2.5)
    n = len(pcm) // 1280
    levels = np.sqrt(np.mean(pcm[:n * 1280].reshape(n, 1280).astype(np.float64) ** 2, axis=1))
    return int((levels > limit).sum()) < 2


def ask_yes_no(client, question, lang="en-IN", english="", noise=0.0):
    """Ask out loud and listen. Anything unclear counts as NO."""
    _phone = CALL.ask_owner(question)              # CALL_PATCH: during a call the phone asks
    if _phone is not None:
        return _phone
    speak(question, lang, english)
    _asked = time.time()
    audio = listen(noise)
    _g = HAND.take_answer(_asked) if HAND.on else None
    if _g is not None:
        log_error(f"DIAG: yes/no from hand gesture -> {_g}")
        return _g
    if not owner_ok():
        log_error("DIAG: yes/no answer was not the owner's voice -> no")
        return False
    said = local_heard().casefold().strip()
    if not said and _was_silent(noise):
        log_error("DIAG: yes/no: silence -> no")
        return False
    if said:
        words = said.replace("jarvis", "").strip()
        answer = not NO_WORDS.search(words) and (
            words in YES_WORDS or words.split(" ")[0] in {"yes", "yeah", "ok", "okay", "sure"})
        log_error(f"DIAG: yes/no heard locally: {said!r} -> {answer}")
        return answer
    try:
        result = ask(
            client,
            [audio, "The user was asked a yes/no question. They may answer in "
                    "English, Kannada (for example houdu / beda) or Hindi. "
                    "Reply with only one word: yes or no. If unclear, reply no."],
            temperature=0
        ).strip().lower()
        log_error(f"DIAG: yes/no from Gemini: {result!r}")
        return result.startswith("yes")
    except Exception as error:
        log_error(error)
        return False


def _is_guest():
    return bool(_BRIDGE[0] and _BRIDGE[0].guest)


def need_permission(client, name, label, noise):
    """Ask once whether JARVIS may use this app. The answer is remembered."""
    if has_permission(name):
        return True
    if ask_yes_no(client, f"You have not given me permission to use {label} yet. "
                          f"Do you allow JARVIS to use {label}?", noise=noise):
        save_permission(name, True)
        speak(f"Thank you. {label} is now allowed.")
        return True
    speak(f"Okay. I will not use {label}.")
    return False


def set_clipboard(text):
    k = ctypes.windll.kernel32
    u = ctypes.windll.user32
    k.GlobalAlloc.restype = ctypes.c_void_p
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [ctypes.c_void_p]
    k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    u.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    raw = str(text).encode("utf-16-le") + b"\0\0"
    handle = k.GlobalAlloc(0x0042, len(raw))
    pointer = k.GlobalLock(handle)
    ctypes.memmove(pointer, raw, len(raw))
    k.GlobalUnlock(handle)
    for _ in range(20):
        if u.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return False
    u.EmptyClipboard()
    u.SetClipboardData(13, handle)       # 13 = Unicode text
    u.CloseClipboard()
    return True


def instagram_send(username, message):
    """Open the Instagram chat in the browser, paste the message, press Enter."""
    open_url("https://ig.me/m/" + quote(username))
    for _ in range(40):                   # wait up to 20 s for the browser
        time.sleep(0.5)
        if "instagram" in active_window().lower():
            break
    else:
        return False
    return _send_checked("instagram", message, type_it=True)      # AGENT_PATCH


def phone_call(number):
    """Start a call through Windows Phone Link (your phone must be linked)."""
    digits = "".join(c for c in str(number) if c.isdigit())
    if len(digits) == 10:
        digits = "91" + digits
    if len(digits) < 11:
        return False
    os.startfile("tel:+" + digits)
    return True


# ============================================================
# MAIN COMMAND HANDLER
# ============================================================

def _agent_open_app(name):                       # AGENT_PATCH
    n = str(name or "").lower().strip()
    if n in APPS:
        try:
            os.startfile(APPS[n])
            return True
        except OSError:
            return False
    before = FRONT.windows()
    found = open_any_app(n)
    if found:
        FRONT.after(found, before)
    return bool(found)


def _agent_stop_listener(agent):
    """While the agent works, the word "stop" ends it at once (offline, no wake word needed)."""
    try:
        if LOCAL_STT["model"] is None:
            return
        from vosk import KaldiRecognizer
        if CALL.RUN["remote"]:                              # FAST_V1: the owner is on the phone, not in this room
            return
        rec = KaldiRecognizer(LOCAL_STT["model"], RATE)     # FAST_V1: all words, so that a noise is not taken for "stop"
        rec.SetWords(True)
        with sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=1280) as mic:
            while agent.running and not agent.stopped():
                frame = mic.read(1280)[0][:, 0]
                if agent.asking or VOICE_VIZ["speaking"]:
                    rec.Reset()
                    continue
                if rec.AcceptWaveform(np.ascontiguousarray(frame).tobytes()):
                    text = FAST.really_stop(json.loads(rec.Result()))      # FAST_V1
                else:
                    continue
                if text:
                    agent.stop("the word " + text)
    except Exception as error:
        log_error("DIAG: agent stop listener failed: " + repr(error))


def run_agent(client, goal, noise=0.0):
    """AGENT_PATCH: look at the screen, do one step, check it, look again."""
    if not auto_ok("agent"):
        return
    b = _BRIDGE[0]

    def confirm(question):
        agent.asking = True
        try:
            return ask_yes_no(client, question, noise=noise)
        finally:
            agent.asking = False

    agent = AGENT.Agent(
        think=lambda p, s, *see: ask(client, [types.Part.from_bytes(data=x, mime_type="image/jpeg") for x in see] + [p] if see else p, system_instruction=s, response_mime_type="application/json", temperature=0),
        speak=speak, confirm=confirm,
        update=lambda m, s: b.update_state(message=m, status=s) if b else None,
        open_app=_agent_open_app, open_page=AUTO.open_settings,
        hide=b.hide_dashboard if b and b.dashboard_visible else None,
        log=log_error, stop_event=b._stop_event if b else None, stop_listener=_agent_stop_listener)
    return agent.run(str(goal)[:400])


def _care(name):
    """AGENT_PATCH: "click delete", "press buy now": JARVIS does not press those by itself."""
    cost = AGENT.cost_of(name) if len(str(name)) <= 40 else ""
    if cost in ("pay", "delete"):
        speak(f"{name}. That one I leave to you. Please press it yourself.")
        return False
    return not cost or ask_yes_no(CLIENT, f"Shall I press {name}? Yes or no?")


AGENT.SCREEN.CARE = _care


def do(client, cmd, contacts, noise):
    """FAST_V1: the work begins while JARVIS still says what it does"""
    try:
        if str(cmd.get("action") or "").lower().strip() not in ("", "ignore", "answer", "stop"):
            LEARN.acted()                                  # LEARN_V1
        return _do(client, cmd, contacts, noise)
    finally:
        FAST.talked()
        LEARN.after()


def _orders(text):
    """does the sentence itself hold an order to reach somebody (or a yes)? "my mother will be worried" does not"""
    s = str(text or "").casefold()
    return bool(not s or re.match(r"(yes|yeah|yep|ok|okay|sure|haan|houdu|howdu)\b|ಹೌದು|ಸರಿ", s) or re.search(r"\b(send|sent|tell|message|msg|text|sms|whatsapp|call|phone|ring|dial|write|inform|know|say|ask|reply|answer|convey|connect|talk|contact|speak|forward|share|invite|wish|helu|heli|helbidu|hel|kalisu|kalsu|kalsi|kaluhisu|maadu|madu|maadi|madi|bari|bolo|batao|bata|bhejo|karo|kar|instagram|dm)\b|(?:^|\s)(?:ಕಳಿಸು|ಕಳಿಸಿ|ಕಳುಹಿಸು|ಕಳುಹಿಸಿ|ಕಳ್ಸು|ಕಳ್ಸಿ|ಹೇಳು|ಹೇಳಿ|ಹೇಳ್ಬಿಡು|ಹೇಳಿಬಿಡು|ತಿಳಿಸು|ತಿಳಿಸಿ|ಕೇಳು|ಕೇಳಿ|ಮಾಡು|ಮಾಡಿ|ಮಾಡ್ಬಿಡು|ಮಾಡಿಬಿಡು|ಹಾಕು|ಹಾಕಿ|ಬರಿ|ಬರೆ|ಬರೆಯಿರಿ|ಮಾತಾಡು|ಮಾತಾಡಿ|ಕರಿ|ಕರೆ)(?=[\s.!?,]|$)", s))


def _do(client, cmd, contacts, noise):

    action = str(cmd.get("action") or "").lower().strip()

    target = str(cmd.get("target") or "").strip()

    _h = " ".join(re.sub(r"[^a-z ]", " ", str(cmd.get("heard") or "").casefold()).split())      # AGENT_PATCH
    if action == "youtube" and re.fullmatch(r"((hey|ok|okay|please|now|jarvis) )*(open|launch|start) (the |my )?you ?tube( app| website| now| please)*", _h):
        action, target = "app", "youtube"                     # "open YouTube" means open it, not play music
        cmd.update(action=action, target=target, reply="Opening YouTube.", lang="en-IN", reply_en="")
    elif action in ("app", "settings", "control", "website", "google") and not cmd.get("_instant") and AGENT.multi(cmd.get("heard")):
        action, target = "agent", str(cmd.get("heard"))
        cmd.update(action=action, target=target, reply="Okay, I'm on it.", lang="en-IN", reply_en="")

    reply, lang, english = force_kannada_reply(client, cmd)

    # Keep corrected language fields together for the rest of this command.
    cmd["reply"] = reply
    cmd["lang"] = lang
    cmd["reply_en"] = english
    try:
        MEM.log_event(cmd.get("heard"), action, target, cmd.get("message"), reply,
                      guest=bool(_BRIDGE[0] and _BRIDGE[0].guest))
    except Exception as error:
        log_error("DIAG: memory log failed: " + repr(error))

    if action == "ignore":
        return

    if action in ("my_name", "your_name", "connect_phone", "forget_phone"):         # NAMES_PATCH: before "call me ..." can be taken for a phone call
        log_error("DIAG: names -> " + str(name_or_phone((action, target))))
        cmd["reply"] = _BRIDGE[0].last_message if _BRIDGE[0] and action != "connect_phone" else "Scan the code with your phone."
        return

    ROUTER.learn(action, reply)                                    # ROUTER_PATCH: for "save that"

    if action not in ("whatsapp", "instagram", "stop") and not cmd.get("_instant") and CALL.wants(cmd.get("heard")):               # CALL_PATCH
        log_error("DIAG: call -> " + str(CALL.handle(cmd.get("heard"), speak)))
        return

    if action not in ("whatsapp", "instagram", "call", "stop") and not cmd.get("_instant") and POWER.wants(cmd.get("heard")):      # POWER_PATCH
        log_error("DIAG: power -> " + str(POWER.handle(cmd.get("heard"), speak)))
        return

    if action in ROUTER.ACTIONS:                                   # ROUTER_PATCH: the agents, in free words
        log_error("DIAG: router -> " + str(ROUTER.act(action, target, cmd.get("message"), cmd.get("heard"), speak)))
        return

    if action == "stop":
        speak("Goodbye.")
        raise KeyboardInterrupt

    if action in ("whatsapp", "instagram", "call") and (cmd.get("ordered") is False or not _orders(cmd.get("heard"))) and target:      # only a situation, no order: people are reached after the owner's yes
        _m = str(cmd.get("message") or "").strip()
        if not ask_yes_no(client, f"Shall I call {target}?" if action == "call" else f"Shall I write to {target}: {_m}?", noise=noise):
            speak("Okay, I won't."); return

    if action == "whatsapp":

        number = find_contact(target, contacts) or target          # WA_APP_PATCH: else the exact name in WhatsApp

        message = str(cmd.get("message") or "").strip()

        if not message:
            speak(
                "The message is empty.",
                lang,
                english
            )
            return

        if _is_guest() and not ask_yes_no(client, f"Send {message} to {target} on WhatsApp?", noise=noise):      # DIRECT_PATCH
            speak("Okay, I did not send it.")
            return
        speak(f"Sending to {target}: {message}")
        _sent = whatsapp(client, number, message, noise)          # AGENT_PATCH: say only what really happened
        if _sent is True:
            speak("Done. I sent your message on WhatsApp.")
        elif _sent:
            speak("I pressed send, but I could not check that it went. Please look at the chat.")
        else:
            speak("I did not send it, because I could not see your message in the WhatsApp chat box. "
                  "Please make sure WhatsApp Web is logged in in your browser.")
        return

    if action == "instagram":
        people = load_instagram_contacts()
        name = target.lower().strip()
        username = people.get(name) or next(
            (people[n] for n in difflib.get_close_matches(name, list(people), n=1, cutoff=0.8)), None)
        message = str(cmd.get("message") or "").strip()
        if not username:
            speak("I do not have the Instagram username for " + (target or "that person")
                  + ". Please add it to instagram contacts.")
            return
        if not message:
            speak("The message is empty.")
            return
        if _is_guest() and not ask_yes_no(client, f"Send {message} to {target} on Instagram?", noise=noise):    # DIRECT_PATCH
            speak("Okay, I did not send it.")
            return
        _sent = instagram_send(username, message)                 # AGENT_PATCH
        if _sent is True:
            speak("Done. I sent your message on Instagram.")
        elif _sent:
            speak("I pressed send, but I could not check that it went. Please look at the chat.")
        else:
            speak("I did not send it, because I could not check the Instagram chat box. "
                  "Please make sure you are logged in to Instagram in your browser.")
        return

    if action == "call":
        number = find_contact(target, contacts)
        if not number:
            speak("I could not identify that exact contact.", lang, english)
            return
        if _is_guest() and not ask_yes_no(client, f"Call {target} now?", noise=noise):                           # DIRECT_PATCH
            speak("Okay, I will not call.")
            return
        try:
            if phone_call(number):
                speak("Calling " + target + " through Phone Link.")
            else:
                speak("That phone number looks incorrect.")
        except OSError:
            speak("Phone Link is not set up on this computer. Please link your phone in the Phone Link app first.")
        return

    # Speak the response before executing the action.
    # Gemini must not guess real data (battery, reminders) or announce a shutdown before asking.
    if action in ("reminders", "organize", "automate", "script", "permission", "recall", "briefing") or \
            (action == "workflow") or (action == "system" and target.lower() == "health") or \
            (action == "system" and target.lower() in ("battery", "shutdown", "restart")):
        reply = english = ""
    elif action == "help":
        reply, english = "Here is everything I can do.", ""
    if action in ("app", "youtube", "website", "google", "control", "media") and not CALL.RUN["remote"]:      # FAST_V1
        FAST.talk(lambda r=reply, l=lang, e=english: speak(r, l, e))
    else:
        speak(reply, lang, english)

    if action == "google":

        open_url(
            "https://www.google.com/search?q="
            + quote(target)
        )

    elif action == "youtube":

        play_youtube(target, lang)

    elif action == "website":

        parsed = urlparse(target)

        if parsed.scheme == "https" and parsed.netloc:
            open_url(target)
        else:
            speak("That website address is not valid.")

    elif action == "app" and target.lower().strip() in APPS:

        try:
            os.startfile(APPS[target.lower().strip()])
            if target.lower().strip() == "settings":            # FOLLOW_OPEN_PATCH
                follow_remember("settings")
            elif target.lower().strip() == "files":
                follow_remember("folder", "this pc")

        except OSError:
            speak("That application is not available.")

    elif action == "control" and target in KEYS:

        press(
            KEYS[target],
            5 if target.startswith("volume") else 1
        )

    # ---------------- UPGRADES_V1 ----------------
    elif action == "app" and target:
        _before = FRONT.windows()                                   # BRING_FRONT_PATCH
        found = open_any_app(target)
        if found:
            FRONT.after(found, _before)
        log_error(f"DIAG: open any app {target!r} -> {found!r}")
        if not found:
            speak(f"Sorry, I could not find an app called {target} on this computer.")

    elif action == "reminder":
        kind = "timer" if target.lower() in ("", "timer", "a timer") else "reminder"
        due = add_reminder(target, cmd.get("message"), kind)
        log_error(f"DIAG: reminder {target!r} when={cmd.get('message')!r} -> {due}")
        if due is None:
            speak("Sorry, I did not understand when. Say for example, remind me in 10 minutes.")
        elif not reply:
            speak(f"Okay, {'timer set' if kind == 'timer' else 'I will remind you'} {describe_due(due)}.")

    elif action == "reminders":
        if "cancel" in target.lower() or "clear" in target.lower() or "delete" in target.lower():
            clear_reminders()
            speak("All reminders are cancelled.")
        else:
            items = list_reminders()
            if not items:
                speak("You have no reminders.")
            else:
                speak(f"You have {len(items)} reminder{'s' if len(items) > 1 else ''}. " + " ".join(
                    ("A timer" if r['kind'] == 'timer' else r['text']) + " " + describe_due(r['due']) + "."
                    for r in items[:5]))

    elif action == "note":
        if "forget everything" in target.lower() or target.lower() in ("forget", "delete all notes", "clear notes"):
            forget_notes()
            MEM.forget_all_notes()
            if not reply:
                speak("Done. I forgot all your notes.")
        elif add_note(target) and (MEM.add_memory("note", target) or True) and not reply:
            speak("Okay, I will remember that.")

    elif action == "system":
        t = target.lower()
        if t == "health":
            speak(PRO.health_text())
        elif t == "battery":
            speak(battery_text())
        elif t == "lock":
            lock_pc()
        elif t == "screenshot":
            hand_screenshot()
        elif t in ("brightness_up", "brightness_down"):
            v = change_brightness(20 if t == "brightness_up" else -20)
            speak(f"Brightness {v} percent." if v is not None else "Sorry, I cannot change the brightness on this screen.")
        elif t in ("shutdown", "restart"):
            import jarvis_shut                                      # SHUT_PATCH: asks, and looks for unsaved work first
            if not jarvis_shut.only_jarvis(cmd.get("heard")):
                jarvis_shut.off(t == "restart", False, speak)
        elif t == "cancel_shutdown":
            subprocess.Popen(["shutdown", "/a"], creationflags=0x08000000)
            speak("Shutdown cancelled.")

    # ---------------- AUTOMATION_PATCH ----------------
    elif action in ("organize", "script", "settings", "workflow", "automate", "permission") and not auto_ok(action, target):
        pass

    elif action == "permission":
        AUTO.set_automation(target.lower() == "allow_automation")
        speak("Full control is allowed on this computer." if target.lower() == "allow_automation"
              else "Okay, automation is blocked on this computer.")

    elif action == "organize":
        if target.lower() in ("undo", "undo organize", "undo organise"):
            n = AUTO.undo_organize()
            speak(f"Done. I moved {n} files back." if n else "There is nothing to undo.")
        else:
            folder = AUTO.known_folder(target)
            if not folder or not folder.is_dir():
                speak(f"Sorry, I could not find the folder {target}.")
            else:
                plan = AUTO.plan_organize(folder)
                if not plan:
                    speak(f"{folder.name} is already tidy.")
                elif ask_yes_no(client, f"I will sort {len(plan)} files in {folder.name} into folders by type. Shall I do it?", noise=noise):
                    n, counts = AUTO.organize(folder)
                    parts = ", ".join(f"{v} {k.lower()}" for k, v in sorted(counts.items(), key=lambda x: -x[1])[:4])
                    log_error(f"DIAG: organized {folder}: {counts}")
                    if _BRIDGE[0]:
                        _BRIDGE[0].update_state(message=f"Organised {folder.name}: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
                    speak(f"Done. I sorted {n} files: {parts}. Say undo organise to put them back.")
                else:
                    speak("Okay, I left it as it is.")

    elif action == "script":
        path = AUTO.find_script(target)
        if not path:
            names = AUTO.list_scripts()
            speak(f"I could not find a script called {target}. " +
                  (f"Your scripts are: {', '.join(Path(n).stem for n in names[:6])}." if names
                   else "Put your scripts in the scripts folder on the pen drive."))
        else:
            if _BRIDGE[0]:
                _BRIDGE[0].update_state(message=f"Running {path.name}...", status="SYSTEM ACTIVE // WORKING")
            code, out = AUTO.run_file(path)
            log_error(f"DIAG: ran script {path.name} -> {code}")
            if _BRIDGE[0]:
                _BRIDGE[0].update_state(message=f"{path.name}: " + (out[-600:] or "(no output)"), status="SYSTEM ACTIVE // LISTENING")
            first = " ".join(out.split())[:180]
            speak((f"{path.stem} finished. " if code == 0 else f"{path.stem} had an error. ") + first)

    elif action == "settings":
        t = target.lower()
        if t in ("dark_mode", "light_mode"):
            try:
                POWER.remember("the theme change", "theme", t != "dark_mode")      # POWER_PATCH: "undo that"
                AUTO.set_dark_mode(t == "dark_mode")
                speak("Dark mode on." if t == "dark_mode" else "Light mode on.")
            except Exception as error:
                log_error(error)
                speak("Sorry, I could not change the theme.")
        elif not AUTO.open_settings(t):
            try:
                import jarvis_follow as _JF                      # STOP_GOBACK_PATCH: knows ~60 pages + live screen
                _ok = _JF.follow_open("in settings open " + t.replace("_", " "), lambda _m: None)
            except Exception as _e:
                _ok = None; log_error("DIAG: settings via follow failed: " + repr(_e))
            if not _ok or str(_ok).startswith("not found"):
                speak(f"Sorry, I could not find {target} in Settings.")

    elif action == "media":
        t = target.lower().replace(" ", "")
        if t.startswith("volume:"):
            try:
                speak(f"Volume {AUTO.set_volume(int(re.sub(r'[^0-9]', '', t) or 50))} percent.")
            except Exception as error:
                log_error(error)
        elif t in AUTO.MEDIA_KEYS:
            AUTO.press_key(AUTO.MEDIA_KEYS[t], 5 if t.startswith("volume") else 1)

    elif action == "workflow":
        mode = str(cmd.get("message") or "run").lower()
        if mode == "list":
            wf = AUTO.workflows()
            speak(("Your workflows are: " + ", ".join(wf) + ".") if wf else "You have no workflows yet. Say for example: create a workflow called study time.")
        elif mode == "create":
            steps = cmd.get("steps") or []
            if not isinstance(steps, list) or not steps:
                speak("Tell me the steps too. For example: create a workflow called study time that opens lofi music and turns on study mode.")
            else:
                AUTO.save_workflow(target, steps)
                speak(f"Saved the workflow {target} with {len(steps)} steps: " + ", then ".join(steps[:5]) + ".")
        elif mode == "delete":
            key = AUTO.delete_workflow(target)
            speak(f"Deleted the workflow {key}." if key else f"I could not find a workflow called {target}.")
        else:
            key = AUTO.find_workflow(target)
            if not key:
                speak(f"I could not find a workflow called {target}.")
            else:
                steps = AUTO.workflows()[key]
                log_error(f"DIAG: running workflow {key}: {steps}")
                speak(f"Running {key}.")
                b = _BRIDGE[0]

                def _run_steps():
                    for s in steps:
                        if b:
                            b._commands.put("\x01" + s)   # trusted: the owner's own workflow
                        time.sleep(2.5)
                threading.Thread(target=_run_steps, daemon=True).start()

    elif action == "automate":
        try:
            code = AUTO.write_script(client, target)
        except Exception as error:
            log_error(error)
            code = ""
        ok, bad = AUTO.check_script(code) if code else (False, "nothing written")
        log_error(f"DIAG: automate {target!r} -> safe={ok} {bad}")
        if not ok:
            speak("Sorry, I will not do that automatically, because it could delete or damage something.")
        else:
            if _BRIDGE[0]:
                _BRIDGE[0].update_state(message="Task: " + target, status="SYSTEM ACTIVE // CONFIRM")
            if ask_yes_no(client, f"I am ready to {target}. Shall I do it?", noise=noise):
                rc, out = AUTO.run_code(code)
                if _BRIDGE[0]:
                    _BRIDGE[0].update_state(message=(out or "Done.")[-600:], status="SYSTEM ACTIVE // LISTENING")
                speak((" ".join(out.split())[:200] or "Done.") if rc == 0 else "Sorry, the task failed.")
            else:
                speak("Okay, cancelled.")

    # ---------------- MEMORY_PROACTIVE_PATCH ----------------
    elif action == "recall":
        if _BRIDGE[0] and _BRIDGE[0].guest:
            speak("Sorry, my memories are private to my owner.")
        else:
            speak(recall_answer(client, target or cmd.get("heard", "")))

    elif action == "deadline":
        due = add_deadline_with_reminders(target, cmd.get("message"))
        if due:
            speak(f"Got it. {target} is due {describe_due(due)}. I will remind you a day before and an hour before.")
        else:
            speak("Sorry, I did not understand the date. Say for example: my assignment is due on Friday at 5 pm.")

    elif action == "routine":
        m = str(cmd.get("message") or "").lower().strip()
        if m == "list":
            rs = MEM.routines()
            speak(("Your routines: " + ", ".join(f"{r['workflow']} at {r['at']} {r['days']}" for r in rs) + ".")
                  if rs else "You have no routines yet.")
        elif m == "delete":
            MEM.delete_routines(target or None)
            speak("Routine deleted." if target else "All routines deleted.")
        elif not AUTO.find_workflow(target):
            speak(f"First create a workflow called {target}, then I can run it every day.")
        elif re.fullmatch(r"\d{1,2}:\d{2}", m):
            at = f"{int(m.split(':')[0]):02d}:{m.split(':')[1]}"
            MEM.add_routine(AUTO.find_workflow(target), at, str(cmd.get("days") or "daily"))
            speak(f"Okay. I will run {target} every {str(cmd.get('days') or 'day')} at {at}.")
        else:
            speak("Tell me the time too, for example: every day at 7 am.")

    elif action == "agent":                                    # AGENT_PATCH
        run_agent(client, target or cmd.get("heard", ""), noise)

    elif action == "briefing":
        speak(PRO.briefing_text(reminders=list_reminders()))

    elif action == "help":
        if _BRIDGE[0]:
            _BRIDGE[0].show_dashboard()
            _BRIDGE[0].help_open = True


# ============================================================
# ERROR HANDLING
# ============================================================

def explain(error):

    text = str(error)

    if "API_KEY" in text or "API key" in text:
        return "Your API key may be incorrect. Check key dot txt."

    if "429" in text:
        return "The Gemini free limit may have been reached."

    if "503" in text:
        return "The Google server is busy. Please try again."

    if "timed out" in text.lower() or "timeout" in text.lower() or "504" in text:      # AGENT_PATCH
        return "Google is answering slowly right now. Please try again."

    if "connect" in text.lower() or "getaddrinfo" in text:
        return "Please check your internet connection."

    return (
        "Something went wrong. "
        "I saved the details in the error log."
    )


# ============================================================
# USB AUTO START
# ============================================================

WATCHER = r"""
$seen = @{}

while ($true) {

  if (-not (Test-Path $PSCommandPath)) {
    break
  }

  $now = @{}

  foreach ($d in [System.IO.DriveInfo]::GetDrives()) {

    $t = $d.DriveType.ToString()

    if (-not $d.IsReady -or
        ($t -ne 'Removable' -and $t -ne 'Fixed')) {
      continue
    }

    $root = $d.RootDirectory.FullName

    $dir = @(
      "${root}JARVIS\JARVIS",
      "${root}JARVIS"
    ) |
    Where-Object {
      Test-Path "$_\jarvis.py"
    } |
    Select-Object -First 1

    if ($dir) {

      $now[$root] = $true

      if (-not $seen[$root]) {

        Start-Process `
          "$dir\python\pythonw.exe" `
          -ArgumentList "jarvis.py" `
          -WorkingDirectory $dir
      }
    }
  }

  $seen = $now

  Start-Sleep 3
}
"""


STOP_ALL = (
    "Get-CimInstance Win32_Process | Where-Object { "
    "($_.Name -eq 'powershell.exe' -and "
    "$_.CommandLine -like '*JarvisWatche[r]*') -or "
    "($_.Name -eq 'pythonw.exe' -and "
    "$_.CommandLine -like '*jarvis.py*') } | "
    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
)


def stop_all():

    subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            STOP_ALL
        ],
        creationflags=0x08000000
    )


def autostart(on):

    folder = Path(os.environ["APPDATA"])

    watch = folder / "JarvisWatcher" / "watch.ps1"

    launcher = (
        folder /
        "Microsoft/Windows/Start Menu/Programs/Startup/"
        "JarvisWatcher.bat"
    )

    stop_all()

    if on:

        watch.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        watch.write_text(
            WATCHER,
            encoding="utf-8"
        )

        command = (
            f'powershell -NoProfile '
            f'-ExecutionPolicy Bypass '
            f'-WindowStyle Hidden '
            f'-File "{watch}"'
        )

        launcher.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        launcher.write_text(
            f'@start "" /min {command}\r\n',
            encoding="utf-8"
        )

        subprocess.Popen(
            command,
            creationflags=0x08000000
        )

        print("USB JARVIS auto-start enabled.")

    else:

        watch.unlink(missing_ok=True)
        launcher.unlink(missing_ok=True)

        print("USB JARVIS auto-start disabled.")


# ============================================================
# MAIN JARVIS ENGINE
# ============================================================

def robot_pet_command(t):
    """Voice: girl robot / boy robot / dragon pet / change my pet. Returns what to say, or ''."""
    import robot_sprite
    t = " " + t + " "
    p = ""
    if re.search(r" (girl|female|lady) (robot|pet|avatar) | (robot|pet) (girl|female) ", t):
        p = "girl"
    elif re.search(r" (boy|male) (robot|pet|avatar) | (robot|pet) (boy|male) ", t):
        p = "boy"
    elif re.search(r" (dragon|classic) (pet|robot)? ", t) and re.search(r" (change|switch|use|show|want|back|classic|dragon pet) ", t + " "):
        p = "dragon"
    if p:
        robot_sprite.set_choice(p)
        return "Classic dragon is back." if p == "dragon" else f"Okay, I'm your {p} robot now."
    if re.search(r" (change|switch|choose|pick) (my |the |your )?(pet|robot|avatar) ", t):
        return "Say boy robot, girl robot, or classic dragon. You can also right-click me and choose Change pet."
    return ""


def main():

    mutex = ctypes.windll.kernel32.CreateMutexW(
        None,
        False,
        "JarvisAssistantRunning"
    )

    if ctypes.windll.kernel32.GetLastError() == 183:
        print("JARVIS is already running.")
        return

    global CLIENT

    command_queue = queue.Queue()
    stop_event = threading.Event()
    bridge = JarvisBridge(command_queue, stop_event)
    CONNECT.start(bridge, lambda t: speak(t), log_error)    # NAMES_PATCH
    bridge._viz = VOICE_VIZ                                # VOICE_RING_PATCH

    runtime_matches = sorted(
        RUNTIME_ROOT.glob("Microsoft.WebView2.FixedVersionRuntime.*.x64")
    )

    if not runtime_matches:
        raise FileNotFoundError(
            "Bundled WebView2 runtime was not found in the WebView2Runtime folder."
        )

    webview.settings["WEBVIEW2_RUNTIME_PATH"] = str(runtime_matches[-1])

    dashboard = BASE / "interface" / "index_native_test.html"

    if not dashboard.is_file():
        raise FileNotFoundError(
            "Test dashboard not found: interface/index_native_test.html"
        )

    window = webview.create_window(
        "JARVIS",
        url=dashboard.as_uri(),
        js_api=bridge,
        fullscreen=True,
        hidden=True,
        resizable=True
    )

    bridge._window = window

    def assistant_worker():
        log_error("DIAG: assistant worker started")
        FAST.start(log_error)                                      # FAST_V1
        GEMV.LOG[0] = log_error; GEMV.warm()                       # VOICE_V2
        bridge.guest = guest_mode()
        try:
            _BRIDGE[0] = bridge  # UPGRADES_V1_PATCH
            _kf = BASE / "key.txt"
            if not _kf.exists() or not _kf.read_text(encoding="utf-8", errors="ignore").strip():
                bridge.need_key = True
                bridge.show_dashboard()
                speak("Welcome. I am JARVIS. Please type your Gemini key on the screen to start.")
                while bridge.need_key and not stop_event.is_set():
                    time.sleep(0.5)
            client = genai.Client(api_key=api_key(),                       # FAST_TIMEOUT_PATCH: never wait long
                                  http_options=types.HttpOptions(timeout=10000))   # FAST_TIMEOUT2_PATCH: 10 s is Google's minimum
            CLIENT = client
            BAR.start(bridge, VOICE_VIZ, lambda p: ask(client, p, _single=True, response_mime_type="application/json"), log_error)      # BAR_V112
            start_reminder_thread(reminder_due, log=log_error)
            POWER.start()                                          # POWER_PATCH: daily routines
            CALL.start(bridge)                                     # CALL_PATCH: the line to the phone
            try:
                ask_automation_permission(client, bridge)
            except sd.PortAudioError as error:                     # CHECK_1228: no microphone yet: it is asked at the next start
                bridge.perm_card = False
                log_error("DIAG: automation question without a microphone: " + str(error))
            start_memory_and_watcher(client, bridge)
            greeting = daily_briefing(bridge)                      # FAST_V1: it is put together meanwhile
            bridge._hand = HAND
            HAND.on_show = lambda: stop_alarm() if ALARM["on"] else bridge.show_dashboard()
            bridge._on_alarm_stop = stop_alarm
            HAND.on_hide = lambda: bridge.hide_dashboard()       # CHECK_1228: the one that also closes the ears
            HAND.on_screenshot = hand_screenshot
            bridge._on_file = lambda n, m, d: file_lesson(client, bridge, n, m, d)
            globals()["CLIENT"] = client

            contacts = load_contacts()

            prompt = (
                PROMPT
                .replace("APPS_LIST", ", ".join(APPS))
                .replace("INSTAGRAM_LIST", ", ".join(load_instagram_contacts()) or "none")
                .replace(
                    "CONTACT_LIST",
                    ", ".join(list(contacts)[:500])
                )
            )

            _WAKE_THREAD.join()
            wake = _WAKE.get("model") or Model(
                wakeword_models=["hey_jarvis"],
                inference_framework="onnx"
            )

            history = deque(maxlen=6)

            # Remember whether the dashboard is open.
            dash_open = threading.Event()
            noise_level = [0.0]
            real_show = bridge.show_dashboard
            real_hide = bridge.hide_dashboard

            def tracked_show(*args):
                dash_open.set()
                return real_show(*args)

            def tracked_hide(*args):
                dash_open.clear()
                BAR.close_bar()                            # BAR_V112
                return real_hide(*args)

            bridge.show_dashboard = tracked_show
            bridge.hide_dashboard = tracked_hide

            def system_context():
                now = datetime.datetime.now().strftime(
                    "%A, %d %B %Y, %I:%M %p"
                )
                return (
                    f"{prompt}\n"
                    + NAMES.prompt_line() +                    # NAMES_PATCH
                    f"Time now: {now}\n"
                    + ("" if bridge.guest else
                       "SAVED NOTES (things the owner asked you to remember):\n" + (notes_text() or "none") + "\n")
                    + ("" if bridge.guest or not MEM_QUERY[0] else LEARN.context(MEM_QUERY[0]))      # LEARN_V1
                    + ("" if bridge.guest or not MEM_QUERY[0] else
                       "RELEVANT LONG-TERM MEMORY:\n" + ("\n".join(MEM.search(MEM_QUERY[0], 5)) or "none") + "\n")
                    + "Recent talk:\n"
                    + "\n".join(history)
                )

            def update_dashboard(user, cmd, status):
                bridge.update_state(
                    user=user,
                    message=str(cmd.get("reply") or "Command completed."),
                    status=status
                )

            HEARD_LOCAL = "The user said (recognised on this computer, may contain small spelling mistakes): "

            def ask_ahead(text, contents):
                """FAST_V1: only when a first question about the meaning is asked anyway; then both travel at the same time."""
                if CALL.MEANING.needed(text) and not NAMES.match(text) and not ROUTER.plan(text):
                    MEM_QUERY[0] = text
                    context = system_context()
                    FAST.ahead(text, lambda: ask(client, contents, system_instruction=context, response_mime_type="application/json"))

            def process_typed(text):
                cleaned = str(text or "")
                trusted = cleaned.startswith("\x01")      # sent by one of the owner's workflows
                cleaned = NAMES.norm(cleaned.lstrip("\x01").strip())      # NAMES_PATCH
                if not cleaned:
                    return
                _low = cleaned.casefold().strip(" .!?")
                if not trusted and (guest_command(_low) is not None or study_command(_low) is not None
                                    or hand_command(_low) is not None or d3_command(_low) is not None
                                    or MODE_WORDS.search(_low)):
                    log_error("DIAG: typed mode change refused: " + cleaned)
                    bridge.update_state(user=cleaned, message="Modes can only be changed by my owner's voice.",
                                        status="SYSTEM ACTIVE // LISTENING")
                    speak("Sorry. Modes can only be changed by my owner's voice.")
                    return

                lowered = cleaned.casefold().strip(" .!?")
                _g = guest_command(lowered)
                if _g is not None:
                    apply_guest(bridge, _g, cleaned)
                    return
                _s = study_command(lowered)
                if _s is not None:
                    set_study(bridge, _s, cleaned)
                    return
                _h = hand_command(lowered)
                if _h is not None:
                    set_hand(bridge, _h, cleaned)
                    return

                if lowered in {"go", "close", "hide", "hide dashboard"}:
                    bridge.hide_dashboard()
                    bridge.update_state(
                        user=cleaned,
                        message="Dashboard hidden. JARVIS is still listening.",
                        status="SYSTEM ACTIVE // LISTENING"
                    )
                    return

                if ALARM["on"] and re.search(ALARM_STOP_WORDS, lowered):  # ALARM_PATCH
                    stop_alarm()
                    return

                if lowered in {"stop jarvis", "exit jarvis", "quit jarvis"} or is_stop(lowered):
                    speak("Goodbye.", "en-IN")
                    bridge.request_stop()
                    return

                if bridge.study:
                    if lowered in {"stop", "stop teaching", "stop the lesson"}:
                        stop_lesson(); bridge.lesson_status = "done" if bridge.lesson else ""
                        return
                    start_lesson(client, bridge, cleaned)
                    return

                if not trusted:
                    cleaned, _why = LEARN.before(cleaned, speak, lambda q: ask_yes_no(client, q), bridge.guest)      # LEARN_V1
                    if cleaned is None:
                        bridge.update_state(user=lowered, message=LEARN.NOW["did"] or "Learned.", status="SYSTEM ACTIVE // LISTENING")
                        return

                quick_cmd = FAST.instant(cleaned, APPS, "" if bridge.guest else NAMES.owner())      # FAST_V1: no internet needed
                if quick_cmd:
                    bridge.update_state(user=cleaned, status="SYSTEM ACTIVE // WORKING")
                    history.append(f"User: {cleaned} | JARVIS: {quick_cmd['reply']}")
                    do(client, quick_cmd, contacts, 0.0)
                    update_dashboard(cleaned, quick_cmd, "SYSTEM ACTIVE // LISTENING")
                    return

                ask_ahead(cleaned, cleaned)
                if not FAST.for_people(cleaned) and AGENT.multi(cleaned):      # AGENT_PATCH
                    history.append("User: " + cleaned)
                    do(client, {"heard": cleaned, "action": "agent", "target": cleaned, "reply": "Okay, I'm on it.",
                                "lang": "en-IN"}, contacts, 0.0)
                    return

                try:
                    _fo = follow_open(cleaned, speak)                  # FOLLOW_OPEN_PATCH
                except Exception as _e:
                    _fo = None; log_error("DIAG: follow open failed: " + repr(_e))
                if _fo:
                    LEARN.acted(); LEARN.after()                       # LEARN_V1
                    log_error("DIAG: follow open (typed) -> " + _fo)
                    bridge.update_state(user=cleaned, message="Done: " + _fo, status="SYSTEM ACTIVE // LISTENING")
                    return

                bridge.update_state(
                    user=cleaned,
                    status="SYSTEM ACTIVE // PROCESSING"
                )

                MEM_QUERY[0] = cleaned
                raw = FAST.take(cleaned) or ask(
                    client,
                    cleaned,
                    system_instruction=system_context(),
                    response_mime_type="application/json"
                )

                cmd = parse_command(raw)
                cmd["heard"] = str(cmd.get("heard") or cleaned)
                cmd["_spoken_lang"] = (
                    "kn-IN" if contains_kannada(cleaned) else "en-IN"
                )

                if not str(cmd.get("reply") or "").strip():
                    cmd["reply"] = "I couldn't prepare a response. Please try again."

                if str(cmd.get("heard") or "").strip().casefold().strip(" .!?") in {
                    "go", "close", "hide", "hide dashboard"
                }:
                    bridge.hide_dashboard()
                    bridge.update_state(
                        user=cleaned,
                        message="Dashboard hidden. JARVIS is still listening.",
                        status="SYSTEM ACTIVE // LISTENING"
                    )
                    return

                history.append(
                    f"User: {cmd.get('heard', cleaned)} | "
                    f"JARVIS: {cmd.get('reply', '')}"
                )

                do(client, cmd, contacts, 0.0)

                update_dashboard(
                    cleaned,
                    cmd,
                    "SYSTEM ACTIVE // LISTENING"
                )

            NAMES.start(log_error, lambda t: bridge.update_state(message=t))      # NAMES_PATCH
            _auth_set("guest" if bridge.guest else "pending")       # OWNER_AUTH_PATCH
            threading.Thread(target=owner_face_check, args=(bridge,), daemon=True).start()
            if greeting:                                           # FAST_V1
                threading.Thread(target=say_greeting, args=(bridge, greeting), daemon=True).start()
            else:
                speak("JARVIS online.", "en-IN")
            log_error("DIAG: ready")

            while not stop_event.is_set():
                log_error("DIAG: assistant loop cycle started")
                try:
                    if _BARGE["pending"]:                 # BARGE_IN_PATCH: owner talked over JARVIS
                        event, payload = "wake", noise_level[0]
                    elif dash_open.is_set() or BAR.is_open():      # BAR_V112
                        event, payload = wait_for_speech(
                            noise_level[0], command_queue, stop_event
                        )
                    else:
                        event, payload = wait_for_wake(
                            wake, command_queue, stop_event
                        )

                    if event == "stop":
                        break

                    if event == "quiet":                       # BAR_V112
                        bridge.hide_dashboard()
                        continue

                    if event == "typed":
                        CALL.run(payload, process_typed)          # CALL_PATCH
                        continue

                    if event == "wake":
                        noise_level[0] = payload
                        noise = payload
                        hush()                                 # FAST_V1
                        if not dash_open.is_set():
                            BAR.open_bar()                     # BAR_V112: the bar at the top, not the dashboard
                        bridge.update_state(
                            status="SYSTEM ACTIVE // LISTENING"
                        )
                        audio = listen(noise)
                    else:
                        noise = noise_level[0]
                        audio = payload

                    if event == "wake" and CALL.lost() and owner_ok():      # CHECK_1228: the phone is gone, the owner is here
                        CALL.over_now()
                    if ROUTER.THREE.guarding() and not CALL.ears_closed() and owner_ok() and ROUTER.THREE.owner_here():      # THREE_V113: the owner is back
                        continue
                    if ROUTER.THREE.talking() and not ALARM["on"]:       # THREE_V113: the two talk: only the owner's stop counts
                        if is_stop(LOCAL_STT.get("text", "")) and owner_ok():
                            ROUTER.THREE.stop_duo(); _SPEECH_CANCEL.set(); time.sleep(.3); _SPEECH_CANCEL.clear(); speak("Okay, we stop.")
                        continue
                    if CALL.ears_closed() and not ALARM["on"]:             # CALL_EARS_PATCH: said to the phone, not to the room
                        log_error("DIAG: call: the room microphone is ignored during a call")
                        continue

                    if ALARM["on"]:  # ALARM_PATCH
                        _t = LOCAL_STT.get("text", "").lower()
                        if _t:
                            log_error("DIAG: heard during alarm: " + _t)
                        if re.search(ALARM_STOP_WORDS, _t) and owner_ok():
                            stop_alarm()
                        continue

                    if bridge.study and lesson_running():
                        _t = LOCAL_STT.get("text", "").lower().strip()
                        _t = re.sub(r"^(hey )?jarvis ", "", _t)
                        if _t:
                            log_error("DIAG: heard during lesson: " + _t)
                        if study_command(_t) is False:
                            set_study(bridge, False, _t)
                        elif re.search(r"\b(stop|enough|quiet|shut up)\b", _t):
                            stop_lesson()
                            bridge.lesson_status = "done" if bridge.lesson else ""
                            bridge.update_state(message="Lesson stopped. Ask your next question.",
                                                status="SYSTEM ACTIVE // LISTENING")
                        continue

                    if not owner_ok():
                        log_error("DIAG: ignored a voice that is not the owner's")
                        if event == "wake":
                            bridge.hide_dashboard()
                        bridge.update_state(
                            message="Voice not recognised. Only my owner can command me. Please call my owner.",
                            status="SYSTEM ACTIVE // LISTENING"
                        )
                        if len(LOCAL_STT.get("text", "").split()) >= 2:
                            say_not_owner()
                        continue

                    BAR.touch()                                # BAR_V112
                    local_text = local_heard()
                    if NAMES.about(local_text):                # NAMES_PATCH: the offline ears do not know new names; let Gemini hear the sound itself
                        log_error("DIAG: names: this sentence is heard online")
                        local_text = ""
                    quick = re.sub(r"^(hey )?jarvis ", "", local_text)
                    if local_text:
                        log_error("DIAG: local speech: " + local_text
                                  + f" (conf {LOCAL_STT['conf']:.2f})")
                    if quick.strip() in ("", "jarvis", "hey", "hey jarvis") and local_text:      # AGENT_PATCH: only the name was said
                        bridge.update_state(user=local_text, message="Yes?", status="SYSTEM ACTIVE // LISTENING")
                        speak("Yes?")
                        continue
                    if local_text and not bridge.study and not (quick in QUICK_HIDE or is_stop(local_text)):      # LEARN_V1
                        _new, _why = LEARN.before(local_text, speak, lambda q: ask_yes_no(client, q, noise=noise), bridge.guest)
                        if _new is None:
                            bridge.update_state(user=local_text, message=LEARN.NOW["did"] or "Learned.", status="SYSTEM ACTIVE // LISTENING")
                            continue
                        if _why:
                            local_text = _new; quick = re.sub(r"^(hey )?jarvis ", "", local_text)
                    quick_cmd = FAST.instant(local_text, APPS, "" if bridge.guest else NAMES.owner()) if local_text and not bridge.study else None      # FAST_V1
                    if quick_cmd:
                        log_error("DIAG: instant: " + quick_cmd["action"])
                        bridge.update_state(user=local_text, status="SYSTEM ACTIVE // WORKING")
                        history.append(f"User: {local_text} | JARVIS: {quick_cmd['reply']}")
                        do(client, quick_cmd, contacts, noise)
                        update_dashboard(local_text, quick_cmd, "SYSTEM ACTIVE // LISTENING")
                        continue
                    if local_text and not bridge.study:
                        ask_ahead(local_text, [HEARD_LOCAL + local_text, "Reply with the JSON object only."])
                    if local_text and not bridge.study and not FAST.for_people(local_text) and AGENT.multi(local_text):             # AGENT_PATCH
                        bridge.update_state(user=local_text, status="SYSTEM ACTIVE // WORKING")
                        history.append("User: " + local_text)
                        do(client, {"heard": local_text, "action": "agent", "target": local_text,
                                    "reply": "Okay, I'm on it.", "lang": "en-IN"}, contacts, noise)
                        continue
                    _fo = None
                    if local_text:
                        try:
                            _fo = follow_open(local_text, speak)          # FOLLOW_OPEN_PATCH
                        except Exception as _e:
                            log_error("DIAG: follow open failed: " + repr(_e))
                    if _fo:
                        LEARN.acted(); LEARN.after()                       # LEARN_V1
                        log_error("DIAG: follow open -> " + _fo)
                        history.append("User: " + local_text)
                        bridge.update_state(user=local_text, message="Done: " + _fo,
                                            status="SYSTEM ACTIVE // LISTENING")
                        continue
                    if local_text and (quick in QUICK_HIDE
                                       or local_text.removeprefix("hey ") in QUICK_STOP or is_stop(local_text)
                                       or ROUTER.local_mode(quick)):      # ROUTER_PATCH: modes without internet
                        # Instant: no internet needed for Go / Stop.
                        raw = json.dumps({"heard": local_text, "action": "ignore",
                                          "target": "", "message": "", "reply": "",
                                          "lang": "en-IN", "reply_en": ""})
                    else:
                        if local_text:
                            bridge.update_state(user=local_text,
                                                status="SYSTEM ACTIVE // PROCESSING")
                        MEM_QUERY[0] = local_text
                        raw = (FAST.take(local_text) if local_text else None) or ask(
                            client,
                            [(HEARD_LOCAL + local_text)
                             if local_text else audio,
                             "Reply with the JSON object only."],
                            system_instruction=system_context(),
                            response_mime_type="application/json"
                        )

                    cmd = parse_command(raw)

                    cmd["_spoken_lang"] = ("kn-IN" if contains_kannada(cmd.get("heard", "")) else str(cmd.get("lang") or "en-IN"))

                    heard = re.sub(r"\s*(respond to this|reply with the json object only)\.?\s*$", "",
                                   str(cmd.get("heard") or "").strip(), flags=re.I).strip()
                    heard = cmd["heard"] = NAMES.norm(heard)   # NAMES_PATCH
                    if re.sub(r"[^a-z ]", "", heard.casefold()).strip() in {
                            "", "respond to this", "the user said", "silence", "noise",
                            "no speech", "inaudible", "unclear"}:
                        log_error("DIAG: nothing understandable was heard; ignored")
                        bridge.update_state(status="SYSTEM ACTIVE // LISTENING")
                        continue
                    if not local_text and not bridge.study and not is_stop(heard):      # LEARN_V1: Gemini heard this one itself
                        _new, _why = LEARN.before(heard, speak, lambda q: ask_yes_no(client, q, noise=noise), bridge.guest)
                        if _new is None or _why:
                            history.append("User: " + heard)
                            if _new:
                                process_typed(_new)
                            continue
                    print("You:", heard)
                    print("Action:", cmd.get("action", ""))
                    print("Target:", cmd.get("target", ""))

                    normalized = re.sub(
                        r"[^a-z0-9 ]+", " ", heard.casefold()
                    )
                    normalized = " ".join(normalized.split())

                    if normalized in ("jarvis", "hey jarvis", "hey", "hi jarvis", "hello jarvis"):   # AGENT_PATCH
                        bridge.update_state(user=heard, message="Yes?", status="SYSTEM ACTIVE // LISTENING")
                        speak("Yes?", "en-IN")
                        continue

                    _pet = robot_pet_command(normalized)        # ROBOT_PETS_PATCH
                    if _pet:
                        print("You:", heard)
                        bridge.update_state(user=heard, message=_pet, status="SYSTEM ACTIVE // LISTENING")
                        speak(_pet, "en-IN")
                        continue

                    stop_phrases = {
                        "stop jarvis",
                        "jarvis stop",
                        "exit jarvis",
                        "quit jarvis",
                        "shutdown jarvis",
                        "shut down jarvis",
                        "close jarvis",
                        "stop jarvis completely"
                    }

                    if not normalized and not heard:
                        continue

                    if str(cmd.get("action", "")).casefold() == "stop":
                        cmd["action"] = "ignore"

                    if normalized.removeprefix("hey ") in stop_phrases or is_stop(normalized) or is_stop(heard):
                        log_error("DIAG: JARVIS stop command recognized")
                        bridge.request_stop()
                        speak("Goodbye.", "en-IN")
                        break

                    short = re.sub(r"^(hey )?jarvis ", "", normalized)

                    _g = guest_command(short)
                    if _g is not None:
                        apply_guest(bridge, _g, heard)
                        continue

                    _s = study_command(short)
                    if _s is not None:
                        set_study(bridge, _s, heard)
                        continue

                    _kb = {"copy": (0x11, 0x43), "copy that": (0x11, 0x43), "paste": (0x11, 0x56), "paste it": (0x11, 0x56),
                           "select all": (0x11, 0x41), "undo": (0x11, 0x5A)}.get(short.strip(" .!?"))   # COPY_PASTE_PATCH
                    if _kb:
                        k = ctypes.windll.user32.keybd_event
                        k(_kb[0], 0, 0, 0); k(_kb[1], 0, 0, 0); k(_kb[1], 0, 2, 0); k(_kb[0], 0, 2, 0)
                        bridge.update_state(user=heard, message="Done.", status="SYSTEM ACTIVE // LISTENING")
                        continue

                    # SMART_TOOLS_PATCH: focus timer, copied text, explain the screen ----------------
                    _f = SMART.focus_command(short)
                    if _f:
                        if _f[0] == "start":
                            _msg = SMART.FOCUS.start(_f[1], speak, beep=lambda: winsound.Beep(880, 400),
                                                     on_message=lambda m: bridge.update_state(message=m))
                        elif _f[0] == "stop":
                            _msg = SMART.FOCUS.stop()
                        else:
                            _msg = SMART.FOCUS.left_text()
                        bridge.update_state(user=heard, message=_msg, status="SYSTEM ACTIVE // LISTENING")
                        speak(_msg)
                        continue
                    _c = SMART.clip_command(short)
                    if _c:
                        bridge.update_state(user=heard, message="Reading what you copied...", status="SYSTEM ACTIVE // PROCESSING")
                        try:
                            _msg = SMART.clipboard_answer(ask, client, _c[0], _c[1]) or "Sorry, I got no answer."
                        except Exception as _e:
                            log_error("DIAG: clipboard tool failed: " + repr(_e))
                            _msg = "Sorry, I could not do that right now."
                        bridge.update_state(user=heard, message=_msg, status="SYSTEM ACTIVE // LISTENING")
                        speak(_msg, "kn-IN" if (_c[0] == "translate" and _c[1] == "Kannada") else "en-IN")
                        continue
                    _q = SMART.screen_command(short)
                    if _q:
                        bridge.update_state(user=heard, message="Looking at your screen...", status="SYSTEM ACTIVE // PROCESSING")
                        _was = dash_open.is_set()
                        try:
                            _msg = SMART.explain_screen(ask, client, types, heard,
                                                        hide=bridge.hide_dashboard if _was else None,
                                                        show=bridge.show_dashboard if _was else None) or "Sorry, I got no answer."
                        except Exception as _e:
                            log_error("DIAG: screen tool failed: " + repr(_e))
                            _msg = "Sorry, I could not look at the screen right now."
                        bridge.update_state(user=heard, message=_msg, status="SYSTEM ACTIVE // LISTENING")
                        speak(_msg)
                        continue

                    if re.search(r"\b(show|go to)( the| my)? desktop\b|\bminimi[sz]e (all|everything)\b", short):
                        k = ctypes.windll.user32.keybd_event     # EASY_GESTURES_PATCH: Windows + D
                        k(0x5B, 0, 1, 0); k(0x44, 0, 0, 0); k(0x44, 0, 2, 0); k(0x5B, 0, 3, 0)
                        bridge.update_state(user=heard, message="Here is your desktop.", status="SYSTEM ACTIVE // LISTENING")
                        speak("Here is your desktop.")
                        continue

                    if hand_lesson_command(short):          # HAND_LESSON_PATCH
                        run_hand_lesson(bridge, heard)
                        continue

                    if face_command(short, bridge):                # OWNER_AUTH_PATCH
                        continue

                    _h = hand_command(short)
                    if _h is not None:
                        set_hand(bridge, _h, heard)
                        continue

                    _d = d3_command(short)
                    if _d is not None:
                        set_d3(bridge, _d, heard)
                        continue

                    if short in {
                        "go", "go back", "close", "hide",
                        "hide dashboard", "close dashboard",
                        "go back to listening"
                    }:
                        log_error("DIAG: voice hide command recognized")
                        bridge.hide_dashboard()
                        bridge.update_state(
                            user=heard,
                            message="Dashboard hidden. JARVIS is still listening.",
                            status="SYSTEM ACTIVE // LISTENING"
                        )
                        # Clear old wake audio so it does not reopen.
                        for _ in range(40):
                            wake.predict(np.zeros(1280, dtype=np.int16))
                        continue

                    if bridge.study and heard:
                        start_lesson(client, bridge, heard)
                        continue

                    history.append(
                        f"User: {heard} | JARVIS: {cmd.get('reply', '')}"
                    )

                    update_dashboard(
                        heard,
                        cmd,
                        "SYSTEM ACTIVE // PROCESSING"
                    )

                    do(
                        client,
                        cmd,
                        contacts,
                        noise
                    )

                    update_dashboard(
                        heard,
                        cmd,
                        "SYSTEM ACTIVE // LISTENING"
                    )

                except KeyboardInterrupt:
                    stop_event.set()
                    break

                except sd.PortAudioError as error:
                    # Microphone vanished for a moment: reconnect it.
                    log_error("DIAG: microphone error; reconnecting: " + str(error))
                    bridge.update_state(
                        message="Reconnecting the microphone...",
                        status="SYSTEM ACTIVE // RECONNECTING MIC"
                    )
                    try:
                        sd._terminate()
                        sd._initialize()
                    except Exception:
                        log_error(traceback.format_exc())
                    try:                                           # CHECK_1228: typed orders and orders from the phone need no microphone
                        payload = command_queue.get(timeout=2)
                    except queue.Empty:
                        continue
                    try:
                        CALL.run(payload, process_typed)
                    except KeyboardInterrupt:
                        stop_event.set()
                        break
                    except Exception:
                        log_error(traceback.format_exc())
                    continue

                except Exception as error:
                    log_error(traceback.format_exc())
                    print(error)

                    message = explain(error)
                    bridge.update_state(
                        message=str(message),
                        status="SYSTEM ERROR // RETRYING"
                    )
                    speak(message)
                    time.sleep(2)

                for _ in range(40):
                    if stop_event.is_set():
                        break
                    wake.predict(
                        np.zeros(1280, dtype=np.int16)
                    )

        except Exception as error:
            log_error(traceback.format_exc())
            bridge.update_state(
                message=explain(error),
                status="SYSTEM ERROR"
            )
            print(error)
        finally:
            log_error("DIAG: assistant worker entered finally; stopping")
            stop_event.set()
            bridge.update_state(status="SYSTEM STOPPED")
            try:
                if bridge._window:
                    bridge._window.destroy()
            except Exception:
                log_error(traceback.format_exc())

    def start_worker():
        worker = threading.Thread(
            target=assistant_worker,
            name="JARVIS-Assistant",
            daemon=True
        )
        worker.start()

    def on_window_closed(*args):
        log_error("DIAG: window closed event fired")
        if not stop_event.is_set():
            log_error("DIAG: unexpected close; stopping assistant")
            stop_event.set()

    try:
        window.events.closed += on_window_closed
    except Exception:
        log_error(traceback.format_exc())

    print("Starting JARVIS native dashboard with bundled WebView2...")
    webview.start(func=start_worker, debug=False)
    log_error("DIAG: dashboard closed; JARVIS exits completely")   # STOP_GOBACK_PATCH
    try:
        HAND.stop() if getattr(HAND, "on", False) and hasattr(HAND, "stop") else None
    except Exception:
        pass
    os._exit(0)


# ============================================================
# START
# ============================================================

if __name__ == "__main__":

    if (
        len(sys.argv) > 2
        and sys.argv[1] == "--autostart"
    ):

        autostart(
            sys.argv[2] == "on"
        )

        sys.exit()

    try:

        main()

    except Exception:

        log_error(traceback.format_exc())

        raise







