"""FULL PC AUTOMATION (owner only, per-computer permission given by VOICE on first start):
organize files (+undo), run your scripts (pen drive \\scripts), Windows settings, media,
custom workflows, and Gemini-written helper programs (confirmed before running).
Also: the Modes panel shows AUTOMATION. Makes backups first."""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")
MARK = "AUTOMATION_PATCH"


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
    shutil.copy2(path, path.with_name(f"{path.stem}_before_automation_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


patch(BASE / "jarvis_bridge_part.py", [
    ('''        self.alarm = ""          # ALARM_PATCH: text while an alarm is ringing\n''',
     '''        self.alarm = ""          # ALARM_PATCH: text while an alarm is ringing\n'''
     '''        self.perm_card = False   # AUTOMATION_PATCH\n'''),
    ('''            "alarm": self.alarm
        }''',
     '''            "alarm": self.alarm,
            "perm_card": bool(self.perm_card),
            "automation": _automation_state()
        }'''),
    ('''PET_STATE_FILE = ''',
     '''def _automation_state():
    try:
        from automation import automation_state
        return automation_state()
    except Exception:
        return "ask"


PET_STATE_FILE = '''),
])

patch(BASE / "interface" / "extras_ui.js", [
    ('''  window.ExtrasUI = { update(s) {''',
     '''  /* AUTOMATION_PATCH: first-start permission card (answer by VOICE only) */
  const perm = document.createElement("div"); perm.id = "permBox";
  perm.style.cssText = "position:fixed;inset:0;z-index:420;display:none;align-items:center;justify-content:center;background:rgba(0,0,0,.6)";
  perm.innerHTML = `<div class="xcard" style="max-width:720px"><h2>NEW COMPUTER // FULL CONTROL?</h2>
    <div class="sub">JARVIS is asking out loud. Answer with your voice: <b>"Yes"</b> or <b>"No"</b>. (Only the owner's voice counts.)</div>
    <div class="xgrid" style="grid-template-columns:1fr 1fr">
    ${S("FILES", ["Organise folders (Downloads, Desktop...)", "Undo organise", "File tasks: rename, move, zip, find"])}
    ${S("SCRIPTS", ["Run your Python / BAT / PowerShell / Bash scripts", "from the pen drive's <b>scripts</b> folder"])}
    ${S("WINDOWS SETTINGS", ["Dark / light mode", "Open Wi-Fi, Bluetooth, display, sound..."])}
    ${S("MEDIA & WORKFLOWS", ["Play / pause / next / volume", "Your own routines across apps"])}
    </div><div class="sub" style="margin-top:12px">JARVIS never deletes files and asks before anything big. Saved for this computer only.</div></div>`;
  document.body.appendChild(perm);
  window.ExtrasUI = { update(s) {
    perm.style.display = s.perm_card ? "flex" : "none";'''),
])

patch(BASE / "interface" / "modes_ui.js", [
    ('''    {k: "d3", ic: "🧊", nm: "3D VIEW",''',
     '''    {k: "auto", ic: "⚙️", nm: "AUTOMATION", c: "#ff8a1f", hint: 'Say "allow / block automation"'},  /* AUTOMATION_PATCH */
    {k: "d3", ic: "🧊", nm: "3D VIEW",'''),
    ('''    state.owner = !state.guest;''',
     '''    state.owner = !state.guest;
    state.auto = s.automation === "allowed";'''),
])

PROMPT_ADD = '''organize:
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

automate:
Any other computer task with files or folders that the other actions cannot do
(rename, move, copy, create folders or files, zip, find, count, list big files...).
target = a clear, complete description of the task.

permission:
target = allow_automation or block_automation (when the owner says "allow automation" / "block automation").

'''

patch(BASE / "jarvis_desktop_test.py", [
    ("from hand_mode import HandMode  # HAND_MODE_PATCH\n",
     "from hand_mode import HandMode  # HAND_MODE_PATCH\n"
     "import automation as AUTO  # AUTOMATION_PATCH\n"),
    ('''permission:''' if False else '''stop:
Stop JARVIS.
''', PROMPT_ADD + '''stop:
Stop JARVIS.
'''),
    # ---- actions ----
    ('''    elif action == "help":
        if _BRIDGE[0]:''',
     '''    # ---------------- AUTOMATION_PATCH ----------------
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
                AUTO.set_dark_mode(t == "dark_mode")
                speak("Dark mode on." if t == "dark_mode" else "Light mode on.")
            except Exception as error:
                log_error(error)
                speak("Sorry, I could not change the theme.")
        elif not AUTO.open_settings(t):
            speak(f"Sorry, I do not know the {target} setting.")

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
                            b.send_command(s)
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

    elif action == "help":
        if _BRIDGE[0]:'''),
    # gate helper
    ('''def reminder_due(r):''',
     '''def auto_ok(action, target=""):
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


def reminder_due(r):'''),
    # don't let Gemini announce before confirmation / guess script output
    ('''    if action == "reminders" or (action == "system" and target.lower() in ("battery", "shutdown", "restart")):''',
     '''    if action in ("reminders", "organize", "automate", "script", "permission") or (action == "workflow") or \\
            (action == "system" and target.lower() in ("battery", "shutdown", "restart")):'''),
    # ask permission once the worker is ready
    ('''            start_reminder_thread(reminder_due, log=log_error)
''',
     '''            start_reminder_thread(reminder_due, log=log_error)
            ask_automation_permission(client, bridge)
'''),
])
