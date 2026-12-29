// J.A.R.V.I.S. for Mac 1.13: the see-through window for the bar. Started by jarvis_mac.py: osascript -l JavaScript jarvis_bar.js <folder> <state file>
// It only draws. Clicks go through it to the app below, and it ends when the helper ends.
ObjC.import("Cocoa"); ObjC.import("WebKit"); ObjC.import("unistd");
function text(p) { const s = $.NSString.stringWithContentsOfFileEncodingError($(p), $.NSUTF8StringEncoding, null); return s.isNil() ? "" : s.js; }
function run(argv) {
  let at = "start";
  try { return show(argv, x => { at = x; if (argv[2]) console.log("at", x); }); } catch (e) { console.log("stopped after", at + ":", e.message || e); throw e; }
}
function show(argv, step) {
  const app = $.NSApplication.sharedApplication; app.setActivationPolicy(1);                       // no Dock icon
  step("app");
  const scr = $.NSScreen.screens.objectAtIndex(0), f = scr.frame, v = scr.visibleFrame;
  const menu = Math.max(24, f.origin.y + f.size.height - v.origin.y - v.size.height);
  step("screen");
  const win = $.NSWindow.alloc.initWithContentRectStyleMaskBackingDefer(f, 0, 2, false);
  win.setOpaque(false); win.setBackgroundColor($.NSColor.clearColor); win.setHasShadow(false); win.setIgnoresMouseEvents(true); win.setReleasedWhenClosed(false);
  win.setLevel(25); win.setCollectionBehavior(1 | 16 | 256);                                       // on every desktop, also over full-screen apps
  step("window");
  const web = $.WKWebView.alloc.initWithFrameConfiguration($.NSMakeRect(0, 0, f.size.width, f.size.height), $.WKWebViewConfiguration.alloc.init);
  web.setValueForKey($.NSNumber.numberWithBool(false), $("drawsBackground"));
  step("web view");
  web.loadHTMLStringBaseURL($('<!DOCTYPE html><meta charset="utf-8"><style>html,body{margin:0;height:100%;background:transparent;overflow:hidden}canvas{width:100vw;height:100vh;display:block}</style><canvas id="c"></canvas><script>' +
    text(argv[0] + "/bar_view.js") + '\nconst V=JarvisBar(document.getElementById("c"),{top:' + (menu + 6) + '});</script>'), $());
  win.setContentView(web);
  step("page");
  let seen = "", ready = 0, shown = false, off = 0;
  const me = $.getppid();
  while ($.getppid() === me) {
    $.NSRunLoop.currentRunLoop.runUntilDate($.NSDate.dateWithTimeIntervalSinceNow(shown ? 0.04 : 0.08));
    if (web.isLoading) continue;
    if (ready < 3) { ready++; continue; }
    const s = text(argv[1]);
    if (s && s !== seen) {
      seen = s; let o; try { o = JSON.parse(s); } catch (e) { continue; }
      step("state");
      if (o.open && !shown) { win.orderFrontRegardless; shown = true; }
      off = o.open ? 0 : Date.now() + 3000;
      win.setAlphaValue(o.hide ? 0 : 1);
      web.evaluateJavaScriptCompletionHandler($("(" + JSON.stringify(o.steps || []) + ").filter(s=>s.n>(window.N||0)).forEach(s=>{window.N=s.n;V.set(s.d)})"), function (r, e) {});
    }
    if (seen === s) step("drawn");
    if (shown && off && Date.now() > off) { win.orderOut($()); shown = false; off = 0; }
  }
}
