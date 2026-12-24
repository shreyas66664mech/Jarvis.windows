"""LONG-TERM MEMORY (SQLite + full-text search, given to Gemini as context) and PROACTIVE JARVIS
(health / charger / disk alerts, deadlines, routines, daily briefing). Makes backups first."""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")
MARK = "MEMORY_PROACTIVE_PATCH"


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
    shutil.copy2(path, path.with_name(f"{path.stem}_before_memory_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


PROMPT_ADD = '''recall:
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

'''

patch(BASE / "jarvis_desktop_test.py", [
    ("import automation as AUTO  # AUTOMATION_PATCH\n",
     "import automation as AUTO  # AUTOMATION_PATCH\n"
     "import memory_db as MEM  # MEMORY_PROACTIVE_PATCH\n"
     "import proactive as PRO\n"
     "MEM_QUERY = [\"\"]\n"),
    ('''stop:
Stop JARVIS.
''', PROMPT_ADD + '''stop:
Stop JARVIS.
'''),
    ('''system:
Control the computer.
target = lock, battery, screenshot,''',
     '''system:
Control the computer.
target = health (CPU, memory, battery and disk status), lock, battery, screenshot,'''),
    # ---- every command goes into long-term memory ----
    ('''    cmd["reply_en"] = english
''',
     '''    cmd["reply_en"] = english
    try:
        MEM.log_event(cmd.get("heard"), action, target, cmd.get("message"), reply,
                      guest=bool(_BRIDGE[0] and _BRIDGE[0].guest))
    except Exception as error:
        log_error("DIAG: memory log failed: " + repr(error))
'''),
    # don't let Gemini guess memory / health answers before JARVIS looks them up
    ('''    if action in ("reminders", "organize", "automate", "script", "permission") or (action == "workflow") or \\''',
     '''    if action in ("reminders", "organize", "automate", "script", "permission", "recall", "briefing") or \\
            (action == "workflow") or (action == "system" and target.lower() == "health") or \\'''),
    # notes also into the database
    ('''        elif add_note(target) and not reply:''',
     '''        elif add_note(target) and (MEM.add_memory("note", target) or True) and not reply:'''),
    ('''            forget_notes()
''', '''            forget_notes()
            MEM.forget_all_notes()
'''),
    ('''        if t == "battery":
            speak(battery_text())''',
     '''        if t == "health":
            speak(PRO.health_text())
        elif t == "battery":
            speak(battery_text())'''),
    # ---- new actions ----
    ('''    elif action == "help":
        if _BRIDGE[0]:
            _BRIDGE[0].show_dashboard()''',
     '''    # ---------------- MEMORY_PROACTIVE_PATCH ----------------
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
        elif re.fullmatch(r"\\d{1,2}:\\d{2}", m):
            at = f"{int(m.split(':')[0]):02d}:{m.split(':')[1]}"
            MEM.add_routine(AUTO.find_workflow(target), at, str(cmd.get("days") or "daily"))
            speak(f"Okay. I will run {target} every {str(cmd.get('days') or 'day')} at {at}.")
        else:
            speak("Tell me the time too, for example: every day at 7 am.")

    elif action == "briefing":
        speak(PRO.briefing_text(reminders=list_reminders()))

    elif action == "help":
        if _BRIDGE[0]:
            _BRIDGE[0].show_dashboard()'''),
    # ---- helpers ----
    ('''def auto_ok(action, target=""):''',
     '''RECALL_PROMPT = ("You are JARVIS. Answer the owner's question about the past using ONLY the memories below. "
                 "Mention file names and folder paths exactly when they matter. If the memories do not contain the "
                 "answer, say you do not remember that yet. Answer in one to three short spoken sentences.")


def recall_answer(client, question):
    hits = MEM.search(question, 12)
    files = MEM.recent_files(6)
    acts = MEM.last_activity(6)
    ctx = "MEMORIES:\\n" + ("\\n".join(hits) or "none")
    ctx += "\\nRECENTLY USED FILES:\\n" + "\\n".join(f"- {f['name']} ({f['path']})" for f in files)
    ctx += "\\nRECENT COMMANDS:\\n" + "\\n".join(
        f"- {datetime.datetime.fromtimestamp(a['ts']):%a %d %b %I:%M %p}: {a['heard']}" for a in acts)
    ctx += f"\\nNOW: {datetime.datetime.now():%A %d %B %Y %I:%M %p}"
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
    if ALARM["on"] or lesson_running():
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
            b._commands.put("\\x01" + s)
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
    MEM.put("last_briefing", today)
    bridge.show_dashboard()
    text = PRO.briefing_text(reminders=list_reminders())
    bridge.update_state(message=text, status="SYSTEM ACTIVE // BRIEFING")
    speak(text)


def auto_ok(action, target=""):'''),
    # ---- RAG: relevant memories go to Gemini with every command ----
    ('''                       "SAVED NOTES (things the owner asked you to remember):\\n" + (notes_text() or "none") + "\\n")''',
     '''                       "SAVED NOTES (things the owner asked you to remember):\\n" + (notes_text() or "none") + "\\n")
                    + ("" if bridge.guest or not MEM_QUERY[0] else
                       "RELEVANT LONG-TERM MEMORY:\\n" + ("\\n".join(MEM.search(MEM_QUERY[0], 5)) or "none") + "\\n")'''),
    ('''                raw = ask(
                    client,
                    cleaned,
                    system_instruction=system_context(),''',
     '''                MEM_QUERY[0] = cleaned
                raw = ask(
                    client,
                    cleaned,
                    system_instruction=system_context(),'''),
    ('''                        raw = ask(
                            client,
                            [("The user said (recognised on this computer, may contain "''',
     '''                        MEM_QUERY[0] = local_text
                        raw = ask(
                            client,
                            [("The user said (recognised on this computer, may contain "'''),
    # ---- start memory, watcher and the daily briefing ----
    ('''            ask_automation_permission(client, bridge)
''',
     '''            ask_automation_permission(client, bridge)
            start_memory_and_watcher(client, bridge)
            daily_briefing(bridge)
'''),
])
