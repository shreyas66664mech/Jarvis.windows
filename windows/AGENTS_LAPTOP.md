# Laptop JARVIS: the five agents

Part of version 1.11. The phone app has its own copy: [JARVIS.siri](https://github.com/shreyas66664mech/JARVIS.siri/blob/main/docs/AGENTS.md).

| Agent | Needs internet | Say |
|---|---|---|
| 1 Router | no | "Volume 40 and what's the weather" (both at the same time) |
| 2 Laptop control | no | "Set brightness to 40", "Turn on Bluetooth", "Set a timer for 5 minutes" |
| 3 Camera | yes | "What am I holding?", "Read this bill" |
| 4 Deep thinking | yes | "Write a Python program that...", "Compare ... and ..." |
| 5 Memory | no | "My home is at ...", "Take me home", "Where is my bike key", "Save that" |

Any wording works: what the quick rules miss, Gemini sorts by meaning (`PROMPT_MORE` in `jarvis_router.py`).

## Order of decisions
call me / phone a person -> router -> windows, volume, weather, news, research -> open and follow -> offline help -> Gemini

## Files
- `jarvis_router.py`: all five agents. `cloud()` is the only place in it that calls the AI provider.
- `jarvis_tools.json`: the allowed laptop commands. `check()` refuses anything else.
- `patch_router.py`: connects them to `jarvis_desktop_test.py` and `jarvis_meaning.py`. It makes a backup first.
- `answers\`: programs and long answers that JARVIS wrote.

## Without internet
Laptop control, memory, volume, opening apps and the mode words still work, for clear English speech.
A question is saved; later say "Answer my saved question".

## Safety
- Guests cannot use the memory, the camera, or the Wi-Fi and Bluetooth switches.
- Wi-Fi stays on during a call with the phone, because switching it off would end the call.
- One camera picture per question. It goes to Gemini and is not saved.
- Passwords, PINs and card numbers are not saved in the memory.
- The laptop cannot call emergency numbers. It tells you to dial 112 on your phone.
