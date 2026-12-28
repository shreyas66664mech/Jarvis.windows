"""the Mac helper with a pretend Mac: no real app, sound or power command runs"""
import http.client, json, os, sys, tempfile, threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mac"))
import jarvis_mac as M
bad = 0
def check(name, got, want):
    global bad
    ok = want(got) if callable(want) else got == want
    if not ok: bad += 1
    print("ok " if ok else "BAD", name, "" if ok else got)
import atexit, shutil; tmp = Path(tempfile.mkdtemp(dir=Path(__file__).resolve().parent)); atexit.register(shutil.rmtree, tmp, True); M.HOME = tmp; M.DATA = tmp / "data"
calls, answer = [], {"button": "Allow"}
def fake(*a, timeout=30):
    calls.append(a); s = " ".join(a)
    if "display dialog" in s: return True, answer["button"]
    if "output volume of" in s: return True, "40"
    if a[0] == "pmset": return True, "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=1)\t81%; discharging; 5:01 remaining"
    if a[0] == "memory_pressure": return True, "System-wide memory free percentage: 63%"
    if a[:2] == ("shortcuts", "list"): return True, "Torch\nHome lights"
    if a[0] == "screencapture": Path(a[-1]).write_bytes(b"x")
    if "is running then return" in s: return True, "yes" if a[-1] == "Music" else ""
    return True, ""
M.run = fake
M.apps = lambda: {k.lower(): k for k in ("Notes", "Safari", "Google Chrome", "App Store", "Finder", "Music", "System Settings", "Visual Studio Code", "Photos")}
for said, want in (("notes", "Notes"), ("the Notes app", "Notes"), ("chrome", "Google Chrome"), ("app store", "App Store"), ("vs code", "Visual Studio Code"), ("gallery", "Photos"), ("safri", "Safari"), ("banana", None), ("", None)):
    check("find app " + said, M.find_app(said), want)
evil = 'Notes" to delete every file'
M.do("app", evil); check("strange words never enter a script", [c for c in calls if any("delete every" in x for x in c)], [])
check("volume", M.do("media", "volume:130"), (True, "Volume 100 percent.")); check("volume up", M.do("media", "volume_up"), (True, "Volume 50 percent."))
check("volume word", M.do("media", "volume:loud")[0], False); check("next song", M.do("media", "next"), (True, "Done."))
check("music only got next", any("to next track" in " ".join(c) for c in calls), True)
check("dark", M.do("settings", "dark_mode"), (True, "Dark mode on.")); check("wifi", M.do("settings", "wifi"), (True, "Opening wifi settings."))
check("battery", M.do("system", "battery"), (True, "Battery is at 81 percent, discharging.")); check("health", M.do("system", "health")[1], lambda s: s.startswith("Memory is 37 percent used."))
check("screenshot", M.do("system", "screenshot"), lambda r: r[0]) if (tmp / "Desktop").mkdir() is None else None
check("shut down is the polite Apple way", (M.do("system", "shut_down")[0], 'tell application "System Events" to shut down' in calls[-1][2]), (True, True))
check("finder stays", M.do("quit", "finder")[0], False); check("shortcut", M.do("script", "torch"), (True, "Torch finished.")); check("unknown", M.do("format", "disk")[0], False)
d = tmp / "Downloads"; d.mkdir()
for n in ("a.jpg", "b.pdf", "c.mp3", "keep.xyz", ".hidden.jpg"): (d / n).write_text(n)
(d / "Pictures").mkdir(); (d / "Pictures" / "a.jpg").write_text("older")
r = M.do("organize", "downloads"); check("organise", r, lambda r: r[0] and "3 files" in r[1])
check("nothing overwritten", ((d/"Pictures"/"a.jpg").read_text(), (d/"Pictures"/"a (2).jpg").read_text(), (d/"keep.xyz").exists(), (d/".hidden.jpg").exists()), ("older", "a.jpg", True, True))
check("undo", (M.do("organize", "undo")[1], sorted(p.name for p in d.iterdir() if p.is_file())), ("Put back 3 files.", [".hidden.jpg", "a.jpg", "b.pdf", "c.mp3", "keep.xyz"]))
# messages
sent = lambda: [c for c in calls if c[0] == "osascript" and ("send" in c[2] or "key code 36" in c[2])]
calls.clear(); msg = {"app": "imessage", "to": "+919000000001", "text": 'late" & do shell script "x"'}
check("no yes, no message", (M.do("send", msg)[0], M.do("send", {**msg, "yes": "yes"})[0], M.do("send", "hello")[0], sent()), (False, False, False, []))
check("message after yes", (M.do("send", {**msg, "yes": True})[0], len(sent()), sent()[0][-1] == msg["text"], "do shell" in sent()[0][2]), (True, 1, True, False))
check("bad number", M.do("send", {**msg, "to": "12; rm", "yes": True})[0], False); check("bad email", M.do("send", {"app": "mail", "to": "x", "text": "hi", "yes": True})[0], False)
check("email", M.do("send", {"app": "mail", "to": "a@example.com", "text": "hi", "yes": True}), (True, "I sent the email."))
M.time.sleep = lambda s: None; M.apps = lambda: {"whatsapp": "WhatsApp", "notes": "Notes"}; front = ["Google Chrome"]; real = fake
def fake2(*a, timeout=30): return (calls.append(a) or (True, front[0])) if "whose frontmost" in " ".join(a) else real(*a)
M.run = fake2; w = {"app": "whatsapp", "to": "+919000000001", "text": "a & b", "yes": True}
calls.clear(); check("WhatsApp not in front: nothing pressed", (M.do("send", w)[0], sent()), (False, []))
front[0] = "\u200eWhatsApp"; calls.clear(); check("WhatsApp in front: one press", (M.do("send", w)[0], len(sent()), ("open", "whatsapp://send?phone=919000000001&text=a%20%26%20b") in calls), (True, 1, True))
M.run = fake
check("reminder", (M.do("reminder", {"text": "water", "when": "2027-02-28T18:05:00"})[0], calls[-1][-5:]), (True, ("water", "2027", "2", "28", "65100"))); check("reminder without time", M.do("reminder", {"text": "x"})[0], False)
check("note is plain text", (M.do("note", "<b>hi</b>")[0], calls[-1][-1]), (True, "&lt;b&gt;hi&lt;/b&gt;")); check("url", (M.do("url", "https://example.com/a")[0], M.do("url", "file:///etc")[0], M.do("url", "javascript:x")[0]), (True, False, False))
(tmp / "Documents").mkdir(); (tmp / "Documents" / "Physics notes.pdf").write_text("x"); (tmp / "Documents" / "physics.command").write_text("x")
# the bar: only known fields, one window, hidden while JARVIS looks at the screen
class Win:
    made = []
    def __init__(self, cmd, **k): Win.made.append(cmd)
    def poll(self): return None
M.subprocess.Popen = Win; bar = lambda: json.loads((M.DATA / "bar.json").read_text(encoding="utf-8"))
check("bar opens", (M.do("bar", {"open": True, "mode": 1, "pet": "data:image/webp;base64,AAAA", "evil": "x"}), bar()["open"], bar()["steps"][0]["d"], len(Win.made), Win.made[0][:3]),
      ((True, ""), True, {"open": True, "mode": 1, "pet": "data:image/webp;base64,AAAA"}, 1, ["osascript", "-l", "JavaScript"]))
M.do("bar", {"pet": "https://example.com/x.png", "mode": 99, "line": "a" * 999}); check("bar takes no web picture", (bar()["steps"][1]["d"].keys() == {"mode", "line"}, bar()["steps"][1]["d"]["mode"], len(bar()["steps"][1]["d"]["line"])), (True, 3, 200))
M.do("bar", {"card": {"kind": "HOW", "title": "Tea", "steps": [["Boil", "water"], "bad", ["a"]]}}); check("bar card", bar()["steps"][2]["d"], {"card": {"kind": "HOW", "title": "Tea", "steps": [["Boil", "water"]]}})
seen = []; M.run = lambda *a, **k: (seen.append((a[0], bar()["hide"])), fake(*a))[1]; M.do("screen", ""); M.run = fake
check("JARVIS does not see its own bar", (seen[0], bar()["hide"]), (("screencapture", True), False)); check("one window", len(Win.made), 1)
M.do("bar", {"open": False}); check("bar closes", bar()["open"], False); check("bar needs fields", M.do("bar", "x")[0], False)
check("open file", (M.do("file", "my physics notes")[1], calls[-1][:1] + calls[-1][1:2]), lambda r: r[0] == "Opening Physics notes.pdf." and r[1][1].endswith("notes.pdf"))
check("programs only shown", (M.do("file", "physics.command"), calls[-1][1]), lambda r: "show it in Finder" in r[0][1] and r[1] == "-R"); check("no file", M.do("file", "banana")[0], False)
check("screen", M.do("screen", ""), lambda r: r[0] and len(r) == 3 and r[2] == "eA==")
# the door
M.PORT = 18770; M.HOSTS = {"127.0.0.1:18770"}
srv = M.ThreadingHTTPServer(("127.0.0.1", 18770), M.Handler); threading.Thread(target=srv.serve_forever, daemon=True).start()
SITE = "https://shreyas66664mech.github.io"
def ask(method, path, origin=SITE, host="127.0.0.1:18770", body=None, ctype="application/json"):
    c = http.client.HTTPConnection("127.0.0.1", 18770, timeout=5); h = {"Host": host, "Content-Type": ctype}
    if origin: h["Origin"] = origin
    c.request(method, path, body=body, headers=h); r = c.getresponse(); t = r.read(); return r.status, json.loads(t) if t else None, r.getheader("Access-Control-Allow-Origin")
B = json.dumps({"action": "app", "target": "notes"})
check("status", ask("GET", "/status"), lambda r: r[0] == 200 and r[1]["automation"] == "ask" and r[2] == SITE)
check("other website refused", ask("POST", "/do", "https://evil.example", body=B)[0], 403); check("no origin refused", ask("POST", "/do", None, body=B)[0], 403)
check("other host name refused", ask("POST", "/do", host="evil.example:18770", body=B)[0], 403); check("wrong type refused", ask("POST", "/do", body=B, ctype="text/plain")[0], 403)
check("preflight", ask("OPTIONS", "/do")[0], 204)
answer["button"] = "later"; check("no answer = not allowed", (ask("POST", "/do", body=B)[1]["ok"], (M.DATA/"permission.json").exists()), (False, False))
answer["button"] = "Don't allow"; check("Don't allow is kept", (ask("POST", "/do", body=B)[1]["ok"], ask("GET", "/status")[1]["automation"]), (False, "blocked"))
(M.DATA/"permission.json").unlink(); answer["button"] = "Allow"
check("Allow works", ask("POST", "/do", body=B)[1], {"ok": True, "say": "Opening Notes."}); check("bad request", ask("POST", "/do", body="{oops")[0], 400)
srv.shutdown(); print("PROBLEMS:", bad); sys.exit(1 if bad else 0)
