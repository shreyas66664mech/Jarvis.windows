# J.A.R.V.I.S. — your personal AI voice assistant

**Free · English + ಕನ್ನಡ · Windows PC, Android phone and any web browser**

Talk to JARVIS like Iron Man does: *"Hey Jarvis, open YouTube and play a song"*, *"copy this file to Documents"*, *"teach me physics"*.

![JARVIS dashboard](docs/dashboard.jpg)

| Get it | Version | Size | Link |
|---|---|---|---|
| 💻 **Windows PC** (controls the whole computer) | **1.11** | 875 MB | [**⬇ Download for Windows**](https://github.com/shreyas66664mech/Jarvis.windows/releases/download/v1.11/JARVIS_PC_v1.11.zip) |
| 📱 **Android app** | **1.11** | 130 MB | [**⬇ Download APK**](https://github.com/shreyas66664mech/JARVIS.siri/releases/latest/download/JARVIS.apk) |
| 🌐 **Website** (no install, for a computer) | **1.11** | — | [Open the website](https://shreyas66664mech.github.io/Jarvis.windows/) |

---

## What it can do
- **Controls the computer by voice:** opens apps, websites, folders and files, clicks what you name, copies and moves files, types, searches, downloads.
- **Works on the screen step by step,** with a mouse arrow you can see. "Stop" ends it.
- **Understands by meaning,** not only fixed sentences, in English and Kannada.
- **Calls people for you:** "Call my mother and tell her I will come late." JARVIS calls her on WhatsApp, says it is an AI assistant, gives your message, listens, and calls your phone with the answer. If she does not pick up or cuts the call, it sends her your message on WhatsApp.
- **Calls your phone** when a job is finished: two times, 45 seconds each. If you do not pick up or press Decline, it writes to your own WhatsApp chat.
- **Takes orders from your phone,** and shows the laptop's screen or camera live on it.
- **WhatsApp messages** through the WhatsApp app: your order is the yes. A guest is asked first.
- **Five agents:** a router, offline laptop control, the camera ("What am I holding?"), deep thinking and code, and a private memory. See [windows/AGENTS_LAPTOP.md](windows/AGENTS_LAPTOP.md).
- **Closes all apps, shuts down or restarts** by voice. It asks first when work may be unsaved. "Cancel shutdown" stops it. It never takes your Windows password.
- **Knows its owner** by voice and face, with a guest mode.
- **Study mode, hand gestures, eye care, reminders, reading aloud,** YouTube with ad skip, and a desktop robot.

**What the phone and calling features need**
- The [Android app](https://github.com/shreyas66664mech/JARVIS.siri), linked once over a USB cable with `pair_phone.py` (it needs `adb` in `android_tools/platform-tools`, next to the inner JARVIS folder).
- WhatsApp Desktop, signed in, and [VB-CABLE](https://vb-audio.com/Cable/) from its own website.
- Your name in a file `owner_name.txt` in the inner JARVIS folder, so JARVIS can say whose assistant it is.

This has been used on one laptop and one phone so far. Please tell people that an AI assistant may call or text them. The ideas for some of these features came from [Mark LVIII](https://github.com/FatihMakes/Mark-LVIII); the code here is JARVIS's own.

---

## Before you start: get your free Gemini key (2 minutes, one time)
JARVIS's brain is Google Gemini. Every user needs their **own free key**.
1. Open **https://aistudio.google.com/apikey** and sign in with your Google account.
2. Click **Create API key** and copy it (it starts with `AIza…`).
3. Paste it into JARVIS when it asks. The key stays only on **your** device; it is never uploaded.

---

## 💻 Install on a Windows PC (Windows 10 or 11)
1. Click [**Download for Windows**](https://github.com/shreyas66664mech/Jarvis.windows/releases/download/v1.11/JARVIS_PC_v1.11.zip) and wait for the 875 MB file.
2. Right-click `JARVIS_PC_v1.11.zip` → **Extract All…** → **Extract**. Any folder works, even a pen drive.
3. Open the new `JARVIS` folder and double-click **`START JARVIS.exe`**.
   - If Windows shows *"Windows protected your PC"*: click **More info** → **Run anyway**. (This appears for any new app that isn't from a big company.)
4. The first time, paste your **Gemini key** when JARVIS asks.
5. Say **"Hey Jarvis"** … then your command. Say **"help"** to see everything.

**Optional, recommended:**
- Double-click **`Record My Voice.bat`** inside `JARVIS\JARVIS`, so JARVIS obeys **only your voice**.
- Say **"learn my face"** in front of the webcam, so JARVIS also knows you by face when it starts.

Nothing else to install: Python and everything JARVIS needs are already inside the folder.

---

## 📱 Install on an Android phone
The Android app has its own page: [JARVIS.siri](https://github.com/shreyas66664mech/JARVIS.siri).
1. On the phone, open this page and tap [**Download APK**](https://github.com/shreyas66664mech/JARVIS.siri/releases/latest/download/JARVIS.apk) (version 1.11, 130 MB).
2. Open the downloaded **JARVIS.apk** (from the notification or the *Downloads* app).
3. If the phone says *"For your security, your phone is not allowed to install unknown apps"*: tap **Settings** → turn on **Allow from this source** → go back.
4. Tap **Install**. On the home screen, the app is called **Assistant**. Open it.
5. Read the sentences on the screen, so JARVIS learns your voice, then look at the front camera.
6. Allow the **microphone** and the other permissions when asked. Then type your name and your Gemini key.
7. Say **"what time is it"** to test.

All steps and settings are on the [JARVIS.siri page](https://github.com/shreyas66664mech/JARVIS.siri#how-to-install-jarvis-on-your-phone).

## 🍎 iPhone / iPad
There is no JARVIS app for iPhone or iPad. You can try the [website](https://shreyas66664mech.github.io/Jarvis.windows/) in **Safari**, but it is made for computers.

## 🌐 Use it in a browser (no install)
On a computer, open the [website](https://shreyas66664mech.github.io/Jarvis.windows/) in **Chrome or Edge** → tap **ACTIVATE** → allow the microphone → add your Gemini key in **SETTINGS**.
To keep it like an app: Chrome/Edge menu → **Install app** (or tap **⬇ GET JARVIS** → *Install this website as an app*).

---

## What you can say (examples)
| Do this | Say |
|---|---|
| Open things step by step | "open settings" → "open accessibility" → "go back" |
| Folders and files | "open documents" → "open college" → "open notes.pdf" |
| Copy / move files | "copy notes to documents", "cut photos" … "paste here" |
| Click anything on screen | "click save", "open the downloads tab" |
| YouTube | "play Believer on YouTube" (ads are skipped automatically), "skip ad" |
| Search a website | "go to Amazon and search iPhone 15", "search Inception on IMDb" |
| Download | "download it" (presses the page's Download button) |
| Messages and calls | "send Mom I'm coming on WhatsApp", "call Ravi", "add contact Ravi 98450 12345" |
| Study | "study mode on" → "teach me Newton's laws" |
| Reading and health | "read this to me", "eye care mode on", "how long have I used the laptop today" |
| Reminders | "remind me in 10 minutes to drink water", "set an alarm for 6 am" |
| Hand gestures (PC) | "hand mode on" → JARVIS teaches every sign with pictures |
| Stop | "go" hides the dashboard · "okay stop Jarvis" / "Jarvis take rest" switches it off |

Modes (guest, study, hand, eye care…) are changed **only by the owner's voice**.

---

## Privacy
- Your Gemini key, voice print, face print, contacts, notes and memory stay **only on your device**.
- The downloads contain **no personal data** from anyone.
- Only your spoken or typed question is sent to Google Gemini to get an answer.

## Problems?
| Problem | Fix |
|---|---|
| JARVIS doesn't hear me | Say or press **VOICE CHECK**: it shows what's wrong (microphone, permission, volume). |
| "Windows protected your PC" | **More info** → **Run anyway**. |
| Phone won't install the APK | Allow *Install unknown apps* for your browser or Files app (step 3 above). |
| Answers are slow | Check the internet. JARVIS re-sends slow requests by itself after 5 seconds. |
| It doesn't obey me | Record your voice again (PC: `Record My Voice.bat`; web: "learn my voice"). |

## For developers
- `windows/`: source of the PC version, 1.11.
- Website: `index.html` + `jarvis_core.js`, `jarvis_v6.js`, `voice_engine.js`, `jarvis_final.js`, `face_auth.js`, `install.js`.
- PC automation from the website: run `windows/Start Website Bridge.bat` (listens only on this computer, 127.0.0.1:8770), then say *"automation mode on"*.

Made by **[shreyas66664mech](https://github.com/shreyas66664mech)**.
