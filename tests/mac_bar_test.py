"""The see-through bar on a real Mac: is it really on the screen? When not, every building block is tried alone."""
import subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mac"))
import jarvis_mac as M
bad = 0
def show(name, r):
    global bad
    bad += not r[0]; print("ok  " if r[0] else "BAD ", name, "->", str(r[1])[:200], flush=True)
# the see-through window with the bar: is it really on the screen, and does it go away?
import ctypes, os
OUT = Path(os.environ.get("BAR_PICTURES", tempfile.mkdtemp())); OUT.mkdir(parents=True, exist_ok=True)
def picture(name):
    M.run("screencapture", "-x", "-m", "-t", "png", str(OUT / (name + ".png")))
    M.run("sips", "-s", "format", "bmp", str(OUT / (name + ".png")), "--out", str(OUT / "p.bmp")); b = (OUT / "p.bmp").read_bytes() if (OUT / "p.bmp").exists() else b""
    if not b: return 0, 0
    at, w, h, bits = int.from_bytes(b[10:14], "little"), int.from_bytes(b[18:22], "little", signed=True), int.from_bytes(b[22:26], "little", signed=True), int.from_bytes(b[28:30], "little") // 8
    row = (w * bits + 3) // 4 * 4; dark = cyan = 0
    for y in range(0, abs(h) // 2, 3):                          # the upper half, around the middle
        r = at + (y if h < 0 else abs(h) - 1 - y) * row
        for x in range(w * 3 // 10, w * 7 // 10, 3):
            B, G, R = b[r + x * bits], b[r + x * bits + 1], b[r + x * bits + 2]
            dark += R < 16 and G < 16 and B < 20; cyan += B > 200 and G > 180 and R < 140
    return dark, cyan
run_off = picture("0_before"); M.do("bar", {"open": True, "mode": 1}); time.sleep(.2); alive = M.BAR.proc.poll() is None
for i in range(6): time.sleep(.35); picture(f"1_open_{i}")
time.sleep(2.5); run_bar = picture("2_bar")
M.do("bar", {"mode": 3, "say": True, "secs": 8, "line": "A neural network learns from examples."}); M.do("bar", {"card": {"kind": "Concept explanation", "title": "Neural networks", "steps": [["Input layer", "Receives the data."], ["Hidden layers", "Find patterns."], ["Output layer", "Gives the answer."]]}})
time.sleep(3); run_card = picture("3_card"); M.do("bar", {"open": False, "mode": 0}); time.sleep(5); run_end = picture("4_closed")
print("     dark and cyan points: before", run_off, "bar", run_bar, "card", run_card, "closed", run_end)
show("the window runs", (alive and M.BAR.proc.poll() is None, "osascript"))
show("the bar is on the screen", (run_bar[0] > run_off[0] + 300 and run_bar[1] > run_off[1], str(run_bar)))
show("the card is on the screen", (run_card[0] > run_bar[0] + 1500 and run_card[1] > run_bar[1] + 100, str(run_card)))
show("it goes away", (abs(run_end[0] - run_off[0]) < 300, str(run_end)))
print("     its processor time:", M.run("ps", "-o", "time=,rss=", "-p", str(M.BAR.proc.pid))[1])
log = (M.DATA / "bar.log").read_text(errors="replace"); print("bar.log:", log[:1500] or "(empty)")
if M.BAR.proc.poll() is None: M.BAR.proc.kill()
else: print("the window ended with code", M.BAR.proc.returncode)
if bad:
    HEAD = 'ObjC.import("Cocoa"); ObjC.import("WebKit"); ObjC.import("unistd"); const app = $.NSApplication.sharedApplication; app.setActivationPolicy(1); const f = $.NSScreen.screens.objectAtIndex(0).frame;'
    WIN = HEAD + 'const w = $.NSWindow.alloc.initWithContentRectStyleMaskBackingDefer(f, 0, 2, false);'
    WEB = WIN + 'const v = $.WKWebView.alloc.initWithFrameConfiguration($.NSMakeRect(0, 0, 300, 200), $.WKWebViewConfiguration.alloc.init);'
    LOAD = WEB + 'v.loadHTMLStringBaseURL($("<p id=a>x</p>"), $()); w.setContentView(v); const spin = t => $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(t)); spin(1);'
    for name, code in {
        "app": HEAD + "'ok ' + f.size.width", "parent": HEAD + "'ok ' + $.getppid()", "window": WIN + "'ok'", "clear window": WIN + "w.setOpaque(false); w.setBackgroundColor($.NSColor.clearColor); w.setLevel(25); w.setCollectionBehavior(273); w.setIgnoresMouseEvents(true); w.orderFrontRegardless; 'ok'",
        "read a file": HEAD + "const s = $.NSString.stringWithContentsOfFileEncodingError($('/etc/hosts'), $.NSUTF8StringEncoding, null); 'ok ' + s.isNil() + s.js.length", "missing file": HEAD + "const s = $.NSString.stringWithContentsOfFileEncodingError($('/nope'), $.NSUTF8StringEncoding, null); 'ok ' + s.isNil()",
        "web view": WEB + "'ok'", "clear web view": WEB + "v.setValueForKey($.NSNumber.numberWithBool(false), $('drawsBackground')); 'ok'", "clear web view 2": WEB + "v.setValueForKey($(false), 'drawsBackground'); 'ok'",
        "load": LOAD + "'ok ' + v.isLoading", "loading 2": LOAD + "'ok ' + v.loading", "js nil": LOAD + "v.evaluateJavaScriptCompletionHandler($('1+1'), $()); spin(1); 'ok'", "js null": LOAD + "v.evaluateJavaScriptCompletionHandler($('1+1'), null); spin(1); 'ok'",
        "js undefined": LOAD + "v.evaluateJavaScriptCompletionHandler('1+1', undefined); spin(1); 'ok'", "js function": LOAD + "v.evaluateJavaScriptCompletionHandler('1+1', function(a, b) {}); spin(1); 'ok'",
        "hide": WIN + "w.setAlphaValue(0); w.orderOut($()); 'ok'", "hide null": WIN + "w.orderOut(null); 'ok'"}.items():
        try: r = subprocess.run(["osascript", "-l", "JavaScript", "-e", code], capture_output=True, text=True, timeout=20); print("  part", name, "| code", r.returncode, "|", r.stdout.strip()[:80], "|", r.stderr.strip()[-160:].replace("\n", " "), flush=True)
        except subprocess.TimeoutExpired: print("  part", name, "| too slow", flush=True)
print("PROBLEMS:", bad); sys.exit(1 if bad else 0)
