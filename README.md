# J.A.R.V.I.S. — your personal AI voice assistant

**Free · English + ಕನ್ನಡ · Windows PC, Android, iPhone, iPad, Mac and web browser**

Talk to JARVIS like Iron Man does: *"Hey Jarvis, open YouTube and play a song"*, *"copy this file to Documents"*, *"teach me physics"*.

![JARVIS dashboard](docs/dashboard.jpg)

| Get it | Version | Size | Link |
|---|---|---|---|
| 💻 **Windows PC** (controls the whole computer) | **1.13** | 884 MB | [**⬇ Download for Windows**](https://github.com/shreyas66664mech/Jarvis.windows/releases/download/v1.13/JARVIS_PC_v1.13.zip) |
| 📱 **Android app** | **1.13** | 130 MB | [**⬇ Download APK**](https://github.com/shreyas66664mech/JARVIS.siri/releases/latest/download/JARVIS.apk) |
| 🍎 **iPhone and iPad** | **1.13** | — | [Open in Safari](https://shreyas66664mech.github.io/Jarvis.windows/), then *Add to Home Screen* |
| 🖥️ **Mac and MacBook** | **1.13** | small | [**⬇ Mac helper**](https://shreyas66664mech.github.io/Jarvis.windows/mac/JARVIS_for_Mac.zip) + the [website](https://shreyas66664mech.github.io/Jarvis.windows/) in Chrome |
| 🌐 **Website** (no install, for a computer) | **1.13** | — | [Open the website](https://shreyas66664mech.github.io/Jarvis.windows/) |

---

## What it can do
- **Controls the computer by voice:** opens apps, websites, folders and files, clicks what you name, copies and moves files, types, searches, downloads.
- **"Hey Jarvis" opens only a small bar** at the top of the screen, on Windows, Android and Mac: the robot jumps through a circle of light, three lines fly up and the bar opens. On Windows and Android it is a small pill: red lines for the owner, blue in guest mode. When JARVIS explains something, the bar grows into a picture card with the steps. "Go" closes it. "Open the dashboard" still shows the big screen. On iPhone and iPad the bar is inside the JARVIS page, because Apple allows no layer over other apps; on a Mac it needs the Mac helper and automation mode.
- **Your own names:** the small settings icon at the top right of the dashboard holds what JARVIS calls you and what you call JARVIS. Name it Ultron and say "Hey Ultron". "Hey Jarvis" always works too. On iPhone and iPad only "Hey Jarvis" wakes it.
- **Works on the screen step by step,** with a mouse arrow you can see. "Stop" ends it.
- **Understands by meaning,** not only fixed sentences, in English and Kannada.
- **A clear new voice,** female or male: say "male voice on", "female voice on" or "next voice". It speaks natural Kannada too: just talk in Kannada, no mode is needed.
- **Learns from its mistakes:** say "no, I meant ..." and it remembers. "What did you learn?" lists the lessons, "forget the last lesson" removes one.
- **Calls people for you:** "Call my mother and tell her I will come late." JARVIS calls her on WhatsApp, says it is an AI assistant, gives your message, listens, and calls your phone with the answer. If she does not pick up or cuts the call, it sends her your message on WhatsApp.
- **Calls your phone** when a job is finished: two times, 45 seconds each. If you do not pick up or press Decline, it writes to your own WhatsApp chat.
- **Takes orders from your phone,** and shows the laptop's screen or camera live on it.
- **WhatsApp messages** through the WhatsApp app: your order is the yes. A guest is asked first.
- **Five agents:** a router, offline laptop control, the camera ("What am I holding?"), deep thinking and code, and a private memory. See [windows/AGENTS_LAPTOP.md](windows/AGENTS_LAPTOP.md).
- **Closes all apps, shuts down or restarts** by voice. It asks first when work may be unsaved. "Cancel shutdown" stops it. It never takes your Windows password.
- **Knows its owner** by voice and face, with a guest mode.
- **Music mode:** "open music mode" turns the camera into an instrument. Pull glowing strings between your hands and strum them, or play a six-string guitar with 12 chords. One hand picks the chord, the other strums. 12 instruments, from guitar and sitar to piano and drums. HOW IT WORKS on its screen shows every hand sign.
- **Laptop and phone talk to each other:** "Discuss with my phone if I should study now or later." Both think for themselves on a full-screen hologram, Number Three gives the verdict, and JARVIS calls you with the result.
- **Number Three guards the laptop:** "Number Three, guard my laptop." If somebody comes, it speaks to them and calls your phone. "Who came?" tells you later. The pictures stay on your laptop.
- **Solves a question on paper:** hold it in front of the camera and say "solve this question". It is explained step by step on the study board.
- **Study mode, hand gestures, eye care, reminders, reading aloud,** YouTube with ad skip, and a desktop robot.

**What the phone and calling features need**
- The [Android app](https://github.com/shreyas66664mech/JARVIS.siri), connected once by scanning a code (see [Connect the phone and the laptop](#connect-the-phone-and-the-laptop)).
- WhatsApp Desktop, signed in, and [VB-CABLE](https://vb-audio.com/Cable/) from its own website.
- Your name in the settings box, so JARVIS can say whose assistant it is.

This has been used on one laptop and one phone so far. Please tell people that an AI assistant may call or text them. The ideas for some of these features came from [Mark LVIII](https://github.com/FatihMakes/Mark-LVIII); the code here is JARVIS's own. The Android app reads the connect code with [ZXing](https://github.com/zxing/zxing) core 3.5.3 (Apache License 2.0).

---

## Before you start: get your free Gemini key (2 minutes, one time)
JARVIS's brain is Google Gemini. Every user needs their **own free key**.
1. Open **https://aistudio.google.com/apikey** and sign in with your Google account.
2. Click **Create API key** and copy it (it starts with `AIza…`).
3. Paste it into JARVIS when it asks. The key stays only on **your** device; it is never uploaded.

---

## 💻 Install on a Windows PC (Windows 10 or 11)
1. Click [**Download for Windows**](https://github.com/shreyas66664mech/Jarvis.windows/releases/download/v1.13/JARVIS_PC_v1.13.zip) and wait for the 884 MB file.
2. Right-click `JARVIS_PC_v1.13.zip` → **Extract All…** → **Extract**. Any folder works, even a pen drive.
3. Open the new `JARVIS` folder and double-click **`START JARVIS.exe`**.
   - If Windows shows *"Windows protected your PC"*: click **More info** → **Run anyway**. (This appears for any new app that isn't from a big company.)
4. The first time, paste your **Gemini key** when JARVIS asks.
5. Say **"Hey Jarvis"** … then your command. Say **"help"** to see everything.

**Optional, recommended:**
- Double-click **`Record My Voice.bat`** inside `JARVIS\JARVIS`, so JARVIS obeys **only your voice**.
- Say **"learn my face"** in front of the webcam, so JARVIS also knows you by face when it starts.

Nothing else to install: Python and everything JARVIS needs are already inside the folder.

### Connect the phone and the laptop
1. Phone: open JARVIS, tap the settings icon, then **Connect laptop**. Android asks for your fingerprint or PIN first.
2. Laptop: say "Hey Jarvis, connect my phone", or press the settings icon in the dashboard, then **Connect phone**.
3. Scan the code on the laptop's screen. Now each one can call the other.

**The first phone becomes the owner.** Each code works for one phone, once, for 2 minutes. If another phone scans a later code, your phone asks you first: **Allow** or **Refuse**. No answer means no.

If JARVIS is on a pen drive, the phone stays connected on every computer. When JARVIS starts on a computer it does not know, your phone asks you too, so somebody who finds the drive cannot simply start it. This needs internet. Anyone who holds the drive can still read the files on it, so take care of it.

Lost your phone? Say "forget my phone" to the laptop. It works only with the owner's saved voice.

---

## 📱 Install on an Android phone
The Android app has its own page: [JARVIS.siri](https://github.com/shreyas66664mech/JARVIS.siri).
1. On the phone, open this page and tap [**Download APK**](https://github.com/shreyas66664mech/JARVIS.siri/releases/latest/download/JARVIS.apk) (version 1.13, 130 MB).
2. Open the downloaded **JARVIS.apk** (from the notification or the *Downloads* app).
3. If the phone says *"For your security, your phone is not allowed to install unknown apps"*: tap **Settings** → turn on **Allow from this source** → go back.
4. Tap **Install**. On the home screen, the app is called **Assistant**. Open it.
5. Read the sentences on the screen, so JARVIS learns your voice, then look at the front camera.
6. Allow the **microphone** and the other permissions when asked. Then type your name and your Gemini key.
7. Say **"what time is it"** to test.

All steps and settings are on the [JARVIS.siri page](https://github.com/shreyas66664mech/JARVIS.siri#how-to-install-jarvis-on-your-phone).

## 🍎 Install on an iPhone or iPad
Apple does not allow free apps outside its App Store, so JARVIS comes as a **Home Screen app**. Nothing to download.
1. Open the [JARVIS website](https://shreyas66664mech.github.io/Jarvis.windows/) in **Safari**.
2. Tap **Share**, then **Add to Home Screen**, then **Add**.
3. Open **JARVIS** from the Home Screen, tap **ACTIVATE** and allow the microphone.
4. Add your name and your free Gemini key. Do this in the Home Screen app, not in Safari: they keep separate settings.
5. Say **"Hey Jarvis, what can you do?"**

**It asks yes or no before it sends.** "Tell Mom on WhatsApp I am late": JARVIS reads the message to you and waits. Say **yes**, **no**, or **"yes, but say ten minutes"**. Guests cannot say yes.

| It can | It cannot (Apple's rules) |
|---|---|
| Talk, answer, study mode, notes, briefing, English and Kannada | Listen while JARVIS is closed or the screen is locked |
| Prepare WhatsApp, SMS, email, calls and FaceTime after your yes | Press send inside WhatsApp or Mail: you tap it |
| Look with the camera: "what is in front of me?", "read this paper" | See the screen of other apps |
| Think deeply and write code, with the full answer on a card | Press buttons inside other apps |
| Remember places: "remember where I parked", "take me there" | Speak to people on a call for you |
| Do several things from one sentence, open well-known apps, run your shortcuts | Ring reminders when JARVIS is closed |

<details><summary><b>Optional: text messages without the extra tap</b></summary>

In Apple's **Shortcuts** app make a new shortcut with the name `JARVIS Send`:
1. Add **Get Dictionary from Input**.
2. Add **Get Dictionary Value**: get *Value* for `text`. Add it once more for `to`, both from the dictionary of step 1.
3. Add **Send Message**: the message is the `text` value, the recipient is the `to` value. Turn off **Show When Run**.

Then tell JARVIS: "send messages with my shortcut". It still asks you yes or no every time.
</details>

<details><summary><b>Optional: start with Siri</b></summary>

Make a shortcut with the name `Ask Jarvis`: **Dictate Text** → **URL Encode** → **Open URLs** with `https://shreyas66664mech.github.io/Jarvis.windows/#ask=` followed by the encoded text. Then say "Hey Siri, Ask Jarvis". It opens in Safari, so add your key there too.
</details>

## 🍎 Install on a Mac or MacBook
1. Open the [JARVIS website](https://shreyas66664mech.github.io/Jarvis.windows/) in **Chrome**. Talking also works in Safari, but Safari blocks control of the Mac.
2. To let JARVIS control the Mac, download the [**Mac helper**](https://shreyas66664mech.github.io/Jarvis.windows/mac/JARVIS_for_Mac.zip) and unzip it.
3. Double-click **`Start JARVIS for Mac.command`**.
   - If macOS says it cannot check the file: **System Settings** → **Privacy & Security** → **Open Anyway**, then start it again.
   - If it asks for Apple's *Command Line Tools*: press **Install**, wait, then start it again.
4. In Chrome, tap **ACTIVATE** and say **"Hey Jarvis, automation mode on"**. The first time, press **Allow**.
5. Try some of these:

| Ask for | Say for example |
|---|---|
| Apps, sound, look | "open Notes", "close Safari", "volume 30", "dark mode" |
| Messages and email | "text Mom I reached", "email a@example.com that I accept". JARVIS asks **yes or no**, and after your yes it sends by itself |
| The screen and the camera | "what is on my screen?", "what am I holding?" |
| Files, notes, reminders | "open my physics file", "write in Apple Notes that rent is due", "remind me at 6". Reminders go into Apple Reminders |
| The Mac | "tidy my downloads", "take a screenshot", "lock the Mac", "shut down the Mac" |

macOS may ask once for more permissions, such as *System Events* or *Screen Recording*. The helper listens only on your own Mac, obeys only the JARVIS website, and never deletes files.

**What is tested:** the page in Safari's engine at iPhone, iPad and Mac sizes, and the Mac helper on a real Mac at GitHub: apps, settings, volume, dark mode, files, screenshots and the screen. **Not yet tested:** a real iPhone or iPad in the hand, and real sending with Messages, Mail and WhatsApp, Apple Notes and Reminders on a Mac. Please report anything that does not work.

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
| Music mode (PC) | "open music mode" → "change to piano", "E minor chord", "clear the strings", "stop music mode" |
| Laptop and phone together (PC) | "discuss with my phone if ...", "Number Three, guard my laptop", "who came?" |
| A question on paper (PC) | "solve this question" |
| Hand gestures (PC) | "hand mode on" → JARVIS teaches every sign with pictures |
| Stop | "go" hides the dashboard · "okay stop Jarvis" / "Jarvis take rest" switches it off |

Modes (guest, study, hand, eye care…) are changed **only by the owner's voice**.

---

## Privacy
- Your Gemini key, voice print, face print, contacts, notes and memory stay **only on your device**.
- The downloads contain **no personal data** from anyone.
- Your spoken or typed question goes to Google Gemini to get an answer, and the answer goes there to be spoken. So does a picture from the camera or the screen, but only when you ask about it.
- Messages between your phone and laptop are locked with your own key (AES-GCM) before they leave. They travel through the free relay ntfy.sh, with ntfy.adminforge.de as a spare.

## Problems?
| Problem | Fix |
|---|---|
| JARVIS doesn't hear me | Say or press **VOICE CHECK**: it shows what's wrong (microphone, permission, volume). |
| "Windows protected your PC" | **More info** → **Run anyway**. |
| Phone won't install the APK | Allow *Install unknown apps* for your browser or Files app (step 3 above). |
| Answers are slow | Check the internet. JARVIS re-sends slow requests by itself after 5 seconds. |
| It doesn't obey me | Record your voice again (PC: `Record My Voice.bat`; web: "learn my voice"). |

## For developers
- `windows/`: source of the PC version, 1.13.
- Website: `index.html` + `jarvis_core.js`, `jarvis_v6.js`, `voice_engine.js`, `jarvis_final.js`, `face_auth.js`, `install.js`, `jarvis_names.js`, `apple.js`, `apple_plus.js` and `apple_bar.js` (iPhone, iPad, Mac).
- `mac/`: source of the Mac helper. `tests/`: its tests, which also run on a Mac at GitHub.
- PC automation from the website: run `windows/Start Website Bridge.bat` (listens only on this computer, 127.0.0.1:8770), then say *"automation mode on"*.

Made by **[shreyas66664mech](https://github.com/shreyas66664mech)**.
