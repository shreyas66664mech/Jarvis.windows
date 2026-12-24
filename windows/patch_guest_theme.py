"""Guest mode fix + blue guest theme + spoken "not my owner" message.
- Guest mode on/off is recognised inside any sentence ("sorry, it is guest mode on").
- Typed commands can switch guest mode too.
- When a voice is not the owner's, JARVIS says so out loud (at most every 15 s).
- The dashboard turns BLUE in guest mode and back to RED in owner mode.
Makes backups first.
"""
import re, shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")


def patch(path, edits, marker):
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    t = raw.decode("utf-8-sig").replace("\r\n", "\n")
    bom = raw.startswith(b"\xef\xbb\xbf")
    if marker in t:
        print(path.name, "already patched"); return
    for a, b in edits:
        if t.count(a) != 1:
            raise SystemExit(f"{path.name}: could not find: {a[:70]!r}")
        t = t.replace(a, b)
    shutil.copy2(path, path.with_name(f"{path.stem}_before_guest_theme_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


# ------------------------------------------------------------ jarvis_desktop_test.py
patch(BASE / "jarvis_desktop_test.py", [
    ("def guest_mode():\n    return has_permission(\"guest_mode\")\n",
     '''def guest_mode():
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


_LAST_REJECT = [0.0]
NOT_OWNER_MSG = ("Sorry, I don't recognise your voice. I only take commands from my owner. "
                 "Please call my owner, or ask for guest mode.")


def say_not_owner():
    if time.time() - _LAST_REJECT[0] > 15:
        _LAST_REJECT[0] = time.time()
        speak(NOT_OWNER_MSG, "en-IN")
'''),
    ('        log_error("DIAG: assistant worker started")\n',
     '        log_error("DIAG: assistant worker started")\n        bridge.guest = guest_mode()\n'),
    ('''                lowered = cleaned.casefold().strip(" .!?")
''',
     '''                lowered = cleaned.casefold().strip(" .!?")
                _g = guest_command(lowered)
                if _g is not None:
                    apply_guest(bridge, _g, cleaned)
                    return
'''),
    ('''                            message="Voice not recognised. I only take commands from Shreyas.",
                            status="SYSTEM ACTIVE // LISTENING"
                        )
                        continue
''',
     '''                            message="Voice not recognised. Only my owner can command me. Please call my owner.",
                            status="SYSTEM ACTIVE // LISTENING"
                        )
                        say_not_owner()
                        continue
'''),
    ('''                    if short in GUEST_ON or short in GUEST_OFF:
                        save_permission("guest_mode", short in GUEST_ON)
                        msg = ("Guest mode is on. I will listen to everyone."
                               if short in GUEST_ON else
                               "Guest mode is off. I will only listen to you.")
                        bridge.update_state(user=heard, message=msg,
                                            status="SYSTEM ACTIVE // LISTENING")
                        speak(msg)
                        continue
''',
     '''                    _g = guest_command(short)
                    if _g is not None:
                        apply_guest(bridge, _g, heard)
                        continue
'''),
], "GUEST_THEME_PATCH")

# ------------------------------------------------------------ jarvis_bridge_part.py
patch(BASE / "jarvis_bridge_part.py", [
    ('        self.dashboard_visible = False\n        self._write_pet_state()\n',
     '        self.dashboard_visible = False\n        self.guest = False  # GUEST_THEME_PATCH\n        self._write_pet_state()\n'),
    ('''            "status": self.status
        }''',
     '''            "status": self.status,
            "guest": bool(self.guest)
        }'''),
], "GUEST_THEME_PATCH")

# ------------------------------------------------------------ dashboard colours
html = BASE / "interface" / "index_native_test.html"
t = html.read_text(encoding="utf-8")
if "GUEST_THEME_PATCH" in t:
    print(html.name, "already patched")
else:
    s0, s1 = t.index("<style>"), t.index("</style>")
    css = t[s0:s1]
    root_line = '  --red:#ff2d3d; --red2:#a3121f; --redglow:rgba(255,45,61,.45);\n'
    assert css.count(root_line) == 1
    body = css.replace(root_line, "@@ROOT@@")
    for a, b in [("rgba(255,45,61,", "rgba(var(--rgb),"), ("rgba(140,10,25,", "rgba(var(--deep1),"),
                 ("rgba(120,10,22,", "rgba(var(--deep2),"), ("rgba(45,8,16,", "rgba(var(--deep3),"),
                 ("#ff4b57", "var(--red3)"), ("#a3121f", "var(--red2)"), ("#ff2d3d", "var(--red)")]:
        body = body.replace(a, b)
    body = body.replace("@@ROOT@@",
        "  /* GUEST_THEME_PATCH: red = owner mode, blue = guest mode */\n"
        "  --red:#ff2d3d; --red2:#a3121f; --red3:#ff4b57; --rgb:255,45,61; --redglow:rgba(255,45,61,.45);\n"
        "  --deep1:140,10,25; --deep2:120,10,22; --deep3:45,8,16;\n")
    body += ("html.guest{--red:#2f7bff; --red2:#123fa8; --red3:#5a9bff; --rgb:47,123,255; --redglow:rgba(47,123,255,.45);\n"
             "  --deep1:10,45,150; --deep2:10,35,125; --deep3:8,18,52}\n"
             "#guestTag{display:none;position:fixed;top:8px;right:12px;z-index:50;padding:4px 12px;border:1.5px solid var(--red);"
             "color:#cfe2ff;background:rgba(var(--deep2),.7);font:700 12px var(--head);letter-spacing:.12em}\n"
             "html.guest #guestTag{display:block}\n")
    t = t[:s0] + body + t[s1:]
    # canvas colours follow the theme
    for a, b in [('const red="rgba(255,45,61,"', 'const red="rgba("+THEME.rgb+","'),
                 ('"#ff2d3d"', 'THEME.hex'), ('"#ff4b57"', 'THEME.hex2')]:
        js0 = t.index("<script>")
        t = t[:js0] + t[js0:].replace(a, b)
    js0 = t.index("<script>") + len("<script>")
    t = t[:js0] + ('\nconst THEME={rgb:"255,45,61",hex:"#ff2d3d",hex2:"#ff4b57"};\n'
                   'function setTheme(guest){ document.documentElement.classList.toggle("guest",!!guest);\n'
                   '  Object.assign(THEME, guest?{rgb:"47,123,255",hex:"#2f7bff",hex2:"#5a9bff"}:{rgb:"255,45,61",hex:"#ff2d3d",hex2:"#ff4b57"}); }\n') + t[js0:]
    a = '    $("you").textContent = s.you ? "SHREYAS: " + s.you : "";\n'
    assert t.count(a) == 1
    t = t.replace(a, '    setTheme(s.guest);\n    $("you").textContent = s.you ? (s.guest ? "GUEST: " : "SHREYAS: ") + s.you : "";\n')
    t = t.replace("<body>", '<body>\n<div id="guestTag">GUEST MODE</div>', 1)
    assert 'id="guestTag"' in t
    shutil.copy2(html, html.with_name(f"index_native_test_before_guest_theme_{STAMP}.html"))
    html.write_text(t, encoding="utf-8")
    print(html.name, "patched")
