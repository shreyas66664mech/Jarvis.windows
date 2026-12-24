import asyncio
import ctypes
import datetime
import difflib
import importlib
import io
import json
import os
import re
import subprocess
import sys
import time
import traceback
import urllib.request
import wave
import webbrowser
import winsound

from collections import deque
from pathlib import Path
from urllib.parse import quote, urlparse

import numpy as np
import sounddevice as sd
from google import genai
from google.genai import types
from openwakeword.model import Model


# ============================================================
# JARVIS CONFIGURATION
# ============================================================

BASE = Path(__file__).resolve().parent

MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash"
]

TTS_MODELS = [
    "gemini-3.8-flash-lite-tts",
    "gemini-3.8-flash-tts"
]

RATE = 16000
WAKE_LEVEL = 0.3

# WhatsApp opens the chat and fills the message, but does not
# press Send. Review the message and send it yourself.
AUTO_SEND = False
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
    "excel": "excel"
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

You must understand spoken English, Kannada, Kannada mixed with
English, Hindi, Tamil, Telugu, Malayalam and other Indian languages.

Return exactly one JSON object:

{
 "heard": "",
 "action": "",
 "target": "",
 "message": "",
 "reply": "",
 "lang": "",
 "reply_en": ""
}

AVAILABLE ACTIONS:

answer:
Answer normal questions, maths, time, date and general knowledge.

google:
Search Google for information.
target = search words.

youtube:
Open and play a requested YouTube video or song.
target = exact video or song search words.

website:
Open a website.
target = full HTTPS URL.

app:
Open an application.
target = one of APPS_LIST.

control:
Control volume or media.
target = volume_up, volume_down, mute or play_pause.

whatsapp:
Prepare a WhatsApp message.
target = exact contact name from CONTACT_LIST.
message = complete message.

stop:
Stop JARVIS.

ignore:
Ignore silence and background noise.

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
8. JARVIS only prepares the message; the user manually presses Send.

KANNADA LANGUAGE RULES:

1. Understand natural spoken Kannada.
2. Understand Kannada mixed with English words.
3. If the user speaks Kannada, reply completely in natural Kannada.
4. Write Kannada replies using Kannada script, not English letters.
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

def speak_windows(text):
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "(New-Object System.Speech.Synthesis.SpeechSynthesizer)"
        ".Speak([Console]::In.ReadToEnd())"
    )

    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            input=str(text),
            encoding="utf-8",
            errors="replace",
            timeout=120,
            creationflags=0x08000000
        )
    except Exception as error:
        log_error(error)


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
        voices = asyncio.run(edge_tts.list_voices())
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

        result = mci(
            "play jarvisvoice wait",
            error_buffer,
            len(error_buffer),
            None
        )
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
    text = str(text or "").strip()
    if not text:
        return

    lang = detect_language(text, lang)
    print("JARVIS:", text)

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

def loud(frame):
    return float(
        np.sqrt(
            np.mean(frame.astype(np.float64) ** 2)
        )
    )


def wait_for_wake(wake):
    print("\nSay 'Hey Jarvis'...")

    levels = deque(maxlen=50)

    with sd.InputStream(
        samplerate=RATE,
        channels=1,
        dtype="int16"
    ) as mic:

        while True:
            frame = mic.read(1280)[0][:, 0]

            levels.append(loud(frame))

            boosted = np.clip(
                frame.astype(np.int32) * 2,
                -32768,
                32767
            ).astype(np.int16)

            if max(wake.predict(boosted).values()) > WAKE_LEVEL:
                return float(np.median(levels))


def listen(noise):
    winsound.Beep(1000, 200)

    limit = max(120, noise * 2.5)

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

            if loud(frame) > limit:
                started = True
                quiet = 0
            else:
                quiet += 1

            if (started and quiet > 19) or (
                not started and i > 87
            ):
                break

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

def ask(client, contents, **config):
    last = None

    for model in MODELS:
        try:
            response = client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(**config)
            )

            return response.text or ""

        except Exception as error:
            last = error
            error_text = str(error)

            # Quota/rate-limit errors should not trigger more model requests.
            if "429" in error_text:
                break

            # Try another model only for availability or temporary server errors.
            if not any(
                code in error_text
                for code in ("404", "500", "503")
            ):
                break

    raise last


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
    firefox = BASE / "firefox" / "FirefoxPortable.exe"

    if firefox.exists():
        subprocess.Popen([str(firefox), url])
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

    if str(lang).startswith("kn"):
        speak("ಯೂಟ್ಯೂಬ್‌ನಲ್ಲಿ ಹುಡುಕುತ್ತಿದ್ದೇನೆ.", "kn-IN")
    else:
        speak("Searching YouTube for " + target)

    video = first_video(target)

    if video:

        url = (
            "https://www.youtube.com/watch?v="
            + video
            + "&autoplay=1"
        )

        open_url(url)

        if str(lang).startswith("kn"):
            speak("ನೀವು ಕೇಳಿದ ವೀಡಿಯೊವನ್ನು ತೆರೆಯುತ್ತಿದ್ದೇನೆ.", "kn-IN")
        else:
            speak("Opening the requested video.")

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

def whatsapp(client, number, message, noise):

    number = "".join(
        c for c in str(number)
        if c.isdigit()
    )

    message = str(message).strip()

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

    speak(
        "I opened the WhatsApp chat and prepared your message. "
        "Please review it and press Send yourself."
    )


# ============================================================
# MAIN COMMAND HANDLER
# ============================================================

def do(client, cmd, contacts, noise):

    action = str(cmd.get("action") or "").lower().strip()

    target = str(cmd.get("target") or "").strip()

    reply, lang, english = force_kannada_reply(client, cmd)

    # Keep corrected language fields together for the rest of this command.
    cmd["reply"] = reply
    cmd["lang"] = lang
    cmd["reply_en"] = english

    if action == "ignore":
        return

    if action == "stop":
        speak("Goodbye.")
        raise KeyboardInterrupt

    if action == "whatsapp":

        number = find_contact(target, contacts)

        if not number:
            speak(
                "I could not identify that exact contact.",
                lang,
                english
            )
            return

        message = str(cmd.get("message") or "").strip()

        if not message:
            speak(
                "The message is empty.",
                lang,
                english
            )
            return

        whatsapp(client, number, message, noise)
        return

    # Speak the response before executing the action.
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

    elif action == "app" and target in APPS:

        try:
            os.startfile(APPS[target])

        except OSError:
            speak("That application is not available.")

    elif action == "control" and target in KEYS:

        press(
            KEYS[target],
            5 if target.startswith("volume") else 1
        )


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

    client = CLIENT = genai.Client(
        api_key=api_key()
    )

    contacts = load_contacts()

    prompt = (
        PROMPT
        .replace("APPS_LIST", ", ".join(APPS))
        .replace(
            "CONTACT_LIST",
            ", ".join(list(contacts)[:500])
        )
    )

    wake = Model(
        wakeword_models=["hey_jarvis"],
        inference_framework="onnx"
    )

    history = deque(maxlen=6)

    speak(
        "JARVIS is ready. Say Hey Jarvis.",
        "en-IN"
    )

    while True:

        try:

            noise = wait_for_wake(wake)

            audio = listen(noise)

            now = datetime.datetime.now().strftime(
                "%A, %d %B %Y, %I:%M %p"
            )

            system = (
                f"{prompt}\n"
                f"Time now: {now}\n"
                "Recent talk:\n"
                + "\n".join(history)
            )

            raw = ask(
                client,
                [audio, "Respond to this."],
                system_instruction=system,
                response_mime_type="application/json"
            )

            cmd = parse_command(raw)

            # Detect the language from the original recording, not just
            # from Gemini's first written answer.
            cmd["_spoken_lang"] = identify_spoken_language(
                client, audio, cmd.get("heard", "")
            )

            print("You:", cmd.get("heard", ""))

            print("Action:", cmd.get("action", ""))

            print("Target:", cmd.get("target", ""))

            history.append(
                f"User: {cmd.get('heard', '')} | "
                f"JARVIS: {cmd.get('reply', '')}"
            )

            if cmd.get("action") == "stop":
                speak("Goodbye.")
                break

            do(
                client,
                cmd,
                contacts,
                noise
            )

        except KeyboardInterrupt:
            break

        except Exception as error:

            log_error(traceback.format_exc())

            print(error)

            speak(explain(error))

            time.sleep(3)

        for _ in range(40):

            wake.predict(
                np.zeros(1280, dtype=np.int16)
            )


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



