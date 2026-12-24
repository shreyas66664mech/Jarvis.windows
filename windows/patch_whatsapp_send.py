"""WhatsApp: "open WhatsApp" works, and messages are really sent.
- "open WhatsApp / Instagram / YouTube" opens it in the browser.
- "Send hi to Mom on WhatsApp": asks once for permission to use WhatsApp,
  asks "Send hi to Mom on WhatsApp?", then opens WhatsApp Web with the
  message filled in and presses Enter (send) by itself.
Makes a backup first.
"""
import shutil, time
from pathlib import Path

p = Path(__file__).resolve().parent / "jarvis_desktop_test.py"
t = p.read_text(encoding="utf-8")
if "WHATSAPP_SEND_PATCH" in t:
    raise SystemExit("already patched")

edits = [
    ('''# WhatsApp opens the chat and fills the message, but does not
# press Send. Review the message and send it yourself.
AUTO_SEND = False''',
     '''# WHATSAPP_SEND_PATCH: WhatsApp asks you to confirm, then presses Send itself.
AUTO_SEND = True'''),
    ('''    "word": "winword",
    "excel": "excel"
}''',
     '''    "word": "winword",
    "excel": "excel",
    "whatsapp": "https://web.whatsapp.com/",
    "instagram": "https://www.instagram.com/direct/inbox/",
    "youtube": "https://www.youtube.com/"
}'''),
    ('''whatsapp:
Prepare a WhatsApp message.''',
     '''whatsapp:
Send a WhatsApp message ("open WhatsApp" alone is action app, target whatsapp).'''),
    ('''    url = (
        "https://web.whatsapp.com/send?"
        f"phone={number}&text={quote(message)}"
    )

    open_url(url)

    speak(
        "I opened the WhatsApp chat and prepared your message. "
        "Please review it and press Send yourself."
    )
''',
     '''    url = (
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
    time.sleep(9)                         # let WhatsApp Web load the chat
    if "whatsapp" not in active_window().lower():
        return False
    press(0x0D)                           # Enter = send
    time.sleep(0.5)
    return True
'''),
    ('''        whatsapp(client, number, message, noise)
        return
''',
     '''        if not need_permission(client, "whatsapp", "WhatsApp", noise):
            return
        if not ask_yes_no(client, f"Send {message} to {target} on WhatsApp?", noise=noise):
            speak("Okay, I did not send it.")
            return
        speak("Sending.")
        if whatsapp(client, number, message, noise):
            speak("Done. I sent your message on WhatsApp.")
        else:
            speak("I could not open the WhatsApp chat. Please make sure WhatsApp Web is logged in in your browser.")
        return
'''),
]
for a, b in edits:
    if t.count(a) != 1:
        raise SystemExit("could not find: " + a[:70])
    t = t.replace(a, b)

backup = p.with_name(f"jarvis_desktop_test_before_whatsapp_send_{time.strftime('%Y%m%d_%H%M%S')}.py")
shutil.copy2(p, backup)
p.write_text(t, encoding="utf-8")
print("patched; backup:", backup.name)
