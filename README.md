# J.A.R.V.I.S. — Windows

**Open it in a browser (no pen drive needed):** https://shreyas66664mech.github.io/Jarvis.windows/

Chrome or Edge on any PC. Tap **ACTIVATE**, allow the microphone, add your Gemini API key in **SETTINGS** (it stays only in that browser).
To install it like an app: in Chrome/Edge click the **Install** icon in the address bar.

## What works in the browser
- "Hey JARVIS" wake word, owner voice lock ("Hey JARVIS, learn my voice"), guest mode (blue)
- Gesture mode with the webcam (purple): open palm = listen, fist = stop, 👍/👎 = yes/no, ✌️ = repeat
- Gemini brain in English and ಕನ್ನಡ, memory, reminders + alarm, deadlines, daily briefing with weather
- Study mode: teacher on a green chalkboard with formulas, diagrams and 3D
- YouTube, Google, Maps, WhatsApp links

## Only in the full Windows version (`windows/` folder, runs from the pen drive)
Opening PC apps, CPU/RAM/battery alerts, indexing your files, hand mode that moves the mouse, the floating desktop pet.

Run it on a PC with Python 3.13:
```
cd windows
pip install -r requirements.txt
python start_jarvis.py
```
Put your Gemini key in `windows/key.txt` (this file is never uploaded). Voice models go in `windows/models/` (not uploaded: too big).

## First-time setup
The first time you open JARVIS on a computer, a SETUP screen walks you through 4 steps: your name and Gemini key, recording your owner voice, a voice command test, and a hand gesture test. Press SETUP on the start screen to run it again.

## Voice check
If JARVIS doesn't hear you, press **VOICE CHECK** (or say "voice check"). It shows live: microphone permission, voice-file download, sound level, speech, the "Hey JARVIS" score, owner-voice match and what Gemini heard. The line at the bottom says what to fix.

## PC automation from the website
A website can't control Windows by itself. Run **`windows/Start Website Bridge.bat`** (or the same file on the pen drive) and keep its window open. It only listens on this computer (127.0.0.1:8770) and only accepts the JARVIS website. Then say **"Hey JARVIS, automation mode on"** (your voice only). Try "open notepad", "volume 30", "dark mode", "organise my downloads", "lock the computer", "take a screenshot", "how is my computer doing". If Chrome/Edge asks to allow access to apps on this device, click Allow.
