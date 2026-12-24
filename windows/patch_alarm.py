"""ALARM: a reminder / timer keeps ringing (beeps + voice) until the OWNER says "stop"
(or presses STOP, or shows an open palm in hand mode). After 3 minutes it turns off by itself.
Makes backups first."""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")
MARK = "ALARM_PATCH"


def patch(path, edits):
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    bom = raw.startswith(b"\xef\xbb\xbf")
    t = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if MARK in t:
        print(path.name, "already patched"); return
    for a, b in edits:
        if t.count(a) != 1:
            raise SystemExit(f"{path.name}: could not find: {a[:70]!r}")
        t = t.replace(a, b)
    shutil.copy2(path, path.with_name(f"{path.stem}_before_alarm_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


patch(BASE / "jarvis_bridge_part.py", [
    ('''        self.need_key = False   # UPGRADES_V1_PATCH\n        self.help_open = False\n''',
     '''        self.need_key = False   # UPGRADES_V1_PATCH\n        self.help_open = False\n'''
     '''        self.alarm = ""          # ALARM_PATCH: text while an alarm is ringing\n'''
     '''        self._on_alarm_stop = None\n'''),
    ('''            "help_open": bool(self.help_open)
        }
''',
     '''            "help_open": bool(self.help_open),
            "alarm": self.alarm
        }

    def stop_alarm(self):
        if self._on_alarm_stop:
            threading.Thread(target=self._on_alarm_stop, daemon=True).start()
        return True
'''),
])

patch(BASE / "interface" / "extras_ui.js", [
    ('''  window.ExtrasUI = { update(s) { help.classList.toggle("on", !!s.help_open); key.classList.toggle("on", !!s.need_key); } };''',
     '''  /* ALARM_PATCH: big ringing alarm card with a STOP button */
  const ast = document.createElement("style");
  ast.textContent = `#alarmBox{position:fixed;inset:0;z-index:450;display:none;align-items:center;justify-content:center;background:rgba(0,0,0,.55)}
#alarmBox.on{display:flex}
#alarmBox .ac{text-align:center;padding:34px 50px;border:3px solid #ffd84d;border-radius:16px;background:rgba(20,14,0,.95);
  box-shadow:0 0 60px rgba(255,216,77,.5);animation:aring 1s infinite}
#alarmBox .bell{font-size:72px;display:inline-block;animation:ashake .5s infinite}
#alarmBox .at{font:700 30px "Rajdhani",sans-serif;color:#fff;margin:10px 0 6px;max-width:70vw}
#alarmBox .ah{font:600 15px "Rajdhani",sans-serif;color:#ffd84d;margin-bottom:18px}
#alarmBox button{font:700 22px "Orbitron",sans-serif;letter-spacing:.12em;padding:16px 46px;border:0;border-radius:10px;background:#ff3b3b;color:#fff;cursor:pointer}
@keyframes aring{50%{box-shadow:0 0 90px rgba(255,216,77,.85)}}
@keyframes ashake{0%,100%{transform:rotate(-14deg)}50%{transform:rotate(14deg)}}`;
  document.head.appendChild(ast);
  const alarm = document.createElement("div"); alarm.id = "alarmBox";
  alarm.innerHTML = '<div class="ac"><div class="bell">⏰</div><div class="at" id="alarmT"></div><div class="ah">Say "STOP" · press STOP · or show an open palm ✋</div><button id="alarmStop">STOP</button></div>';
  document.body.appendChild(alarm);
  document.getElementById("alarmStop").onclick = () => { const a = api(); if (a && a.stop_alarm) a.stop_alarm(); alarm.classList.remove("on"); };
  window.ExtrasUI = { update(s) {
    help.classList.toggle("on", !!s.help_open); key.classList.toggle("on", !!s.need_key);
    alarm.classList.toggle("on", !!s.alarm); if (s.alarm) document.getElementById("alarmT").textContent = s.alarm;
  } };'''),
])

patch(BASE / "jarvis_desktop_test.py", [
    ('''def reminder_due(r):
    b = _BRIDGE[0]
    text = "Your timer is done." if r.get("kind") == "timer" else "Reminder: " + r.get("text", "")
    log_error("DIAG: reminder due: " + text)
    if b:
        b.show_dashboard()
        b.update_state(message="⏰ " + text, status="SYSTEM ACTIVE // REMINDER")
    for _ in range(3):
        winsound.Beep(1250, 160)
        time.sleep(0.07)
    speak(text)
''',
     '''ALARM = {"on": False, "thread": None}   # ALARM_PATCH
ALARM_MAX = 180                          # seconds: turns off by itself after 3 minutes
ALARM_STOP_WORDS = r"\\b(stop|off|enough|dismiss|shut up|quiet|okay|ok|done|cancel|silence)\\b"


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
'''),
    # voice: while ringing, only "stop" from the owner matters
    ('''                    if bridge.study and lesson_running():''',
     '''                    if ALARM["on"]:  # ALARM_PATCH
                        _t = LOCAL_STT.get("text", "").lower()
                        if _t:
                            log_error("DIAG: heard during alarm: " + _t)
                        if re.search(ALARM_STOP_WORDS, _t) and owner_ok():
                            stop_alarm()
                        continue

                    if bridge.study and lesson_running():'''),
    # typed "stop"
    ('''                if lowered in {"stop jarvis", "exit jarvis", "quit jarvis"}:''',
     '''                if ALARM["on"] and re.search(ALARM_STOP_WORDS, lowered):  # ALARM_PATCH
                    stop_alarm()
                    return

                if lowered in {"stop jarvis", "exit jarvis", "quit jarvis"}:'''),
    # button + open palm stop it too
    ('''            HAND.on_show = bridge.show_dashboard
''',
     '''            HAND.on_show = lambda: stop_alarm() if ALARM["on"] else bridge.show_dashboard()
            bridge._on_alarm_stop = stop_alarm
'''),
])
