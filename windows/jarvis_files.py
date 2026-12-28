"""FILES_WEB_PATCH: file and web jobs by voice.
Files (File Explorer in front, or the folder JARVIS last opened):
  "copy notes.pdf"  /  "cut the photos folder"      -> put it on the Windows clipboard (copy or cut)
  "copy this" / "cut this"                          -> the file you selected
  "paste" / "paste here" / "paste it here"          -> paste into the folder in front
  "copy notes to documents" / "move notes to e drive" / "move notes into college"  -> done directly
Web:
  "go to amazon and search iphone 15", "search inception on imdb", "open wikipedia and search moon"
  "download it" / "download this" / "download that" -> presses the Download button on the page in front
"""
import os, re, shutil, time
from pathlib import Path
from urllib.parse import quote_plus

import jarvis_follow as JF
import jarvis_screen as SCR

SITES = {
    "google": "https://www.google.com/search?q={}", "youtube": "https://www.youtube.com/results?search_query={}",
    "amazon": "https://www.amazon.in/s?k={}", "flipkart": "https://www.flipkart.com/search?q={}",
    "wikipedia": "https://en.wikipedia.org/w/index.php?search={}", "imdb": "https://www.imdb.com/find/?q={}",
    "github": "https://github.com/search?q={}", "netflix": "https://www.netflix.com/search?q={}",
    "prime video": "https://www.primevideo.com/search/ref=atv_nb_sug?phrase={}", "hotstar": "https://www.hotstar.com/in/explore?search_query={}",
    "jiohotstar": "https://www.hotstar.com/in/explore?search_query={}", "spotify": "https://open.spotify.com/search/{}",
    "instagram": "https://www.instagram.com/explore/search/keyword/?q={}", "maps": "https://www.google.com/maps/search/{}",
    "google maps": "https://www.google.com/maps/search/{}", "images": "https://www.google.com/search?tbm=isch&q={}",
    "bing": "https://www.bing.com/search?q={}", "chatgpt": "https://chatgpt.com/?q={}", "stack overflow": "https://stackoverflow.com/search?q={}",
}
_FILL = r"^(hey jarvis|jarvis|okay|ok|now|please|can you|could you|i want to|just)\s+"


def _clean(text):
    t = str(text or "").casefold().strip(" .!?,")
    for _ in range(4):
        t = re.sub(_FILL, "", t)
    return t.replace(" dot ", ".").strip()


def _folder():
    """The folder in front (File Explorer), else the folder JARVIS last opened."""
    h, title, exe = SCR.front_window()
    if h and SCR.kind_of(title, exe) == "explorer":
        p = SCR.explorer_folder(h)
        if p and os.path.isdir(p):
            return h, p
    if JF.FOCUS.get("kind") == "folder" and JF._alive() and os.path.isdir(JF.FOCUS.get("where", "")):
        return 0, JF.FOCUS["where"]
    return 0, ""


def _find(name, folder):
    name = re.sub(r"^(the|my|a|this)\s+", "", name.strip())
    name = re.sub(r"\s+(file|folder|document|photo|picture|video)$", "", name).strip()
    old = dict(JF.FOCUS)
    JF.FOCUS.update(kind="folder", where=folder)
    try:
        return JF._in_folder(name)
    finally:
        JF.FOCUS.clear(); JF.FOCUS.update(old)


def _clipboard(paths, cut):
    ps = ("Add-Type -AssemblyName System.Windows.Forms;"
          "$f=New-Object System.Collections.Specialized.StringCollection;"
          + "".join("[void]$f.Add('%s');" % str(p).replace("'", "''") for p in paths) +
          "$d=New-Object System.Windows.Forms.DataObject; $d.SetFileDropList($f);"
          "$m=New-Object IO.MemoryStream(,[byte[]](%d,0,0,0)); $d.SetData('Preferred DropEffect',$m);"
          "[System.Windows.Forms.Clipboard]::SetDataObject($d,$true); 'ok'" % (2 if cut else 5))
    return "ok" in _ps_sta(ps)


def _ps_sta(script):
    import subprocess
    try:
        return subprocess.run(["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass", "-Command", script],
                              capture_output=True, text=True, timeout=8, creationflags=0x08000000).stdout
    except Exception:
        return ""


def _keys(hwnd, *vk):
    u = SCR.user32
    SCR.focus(hwnd); time.sleep(0.2)
    for k in vk:
        u.keybd_event(k, 0, 0, 0)
    for k in reversed(vk):
        u.keybd_event(k, 0, 2, 0)


def _unique(dest):
    if not dest.exists():
        return dest
    stem, suf = dest.stem, dest.suffix
    for i in range(2, 100):
        d = dest.with_name(f"{stem} ({i}){suf}")
        if not d.exists():
            return d
    return dest


def _target_folder(name, here):
    name = re.sub(r"^(the|my)\s+", "", name.strip())
    name = re.sub(r"\s+folder$", "", name).strip()
    k = JF._known(name)
    if isinstance(k, Path):
        return k
    if here:
        p = _find(name, here)
        if p and p.is_dir():
            return p
    return None


def files(text, say):
    t = _clean(text)
    # one step: copy/move X to Y
    m = re.match(r"^(copy|move|cut)\s+(.+?)\s+(?:to|into|in)\s+(?:the\s+)?(.+)$", t)
    if m:
        verb, what, where = m.groups()
        hwnd, here = _folder()
        if not here:
            say("Open the folder with that file first."); return "files: no folder"
        src = _find(what, here)
        dst = _target_folder(where, here)
        if not src:
            say(f"I can't see {what} in {Path(here).name or here}."); return "files: not found " + what
        if not dst:
            say(f"I don't know the folder {where}."); return "files: no target " + where
        out = _unique(dst / src.name)
        if verb == "copy":
            (shutil.copytree if src.is_dir() else shutil.copy2)(src, out)
        else:
            shutil.move(str(src), str(out))
        import jarvis_power as _P                              # POWER_PATCH: "undo that"
        _P.copied(out) if verb == "copy" else _P.moved(src, out)
        say(f"{'Copied' if verb == 'copy' else 'Moved'} {src.name} to {dst.name or dst}.")
        return f"files: {verb} {src} -> {out}"
    # copy / cut on the clipboard
    m = re.match(r"^(copy|cut)\s+(.+)$", t)
    if m and m.group(2) not in ("that", "it", "this text", "the text", "all"):
        verb, what = m.groups()
        hwnd, here = _folder()
        if not here:
            return None                                    # not about files: Ctrl+C as before
        if what in ("this", "this file", "these", "these files", "selected", "the selected file", "this folder"):
            if not hwnd:
                return None
            _keys(hwnd, 0x11, 0x58 if verb == "cut" else 0x43)
            say(("Cut" if verb == "cut" else "Copied") + ". Now open the folder and say paste here.")
            return f"files: {verb} selection"
        src = _find(what, here)
        if not src:
            say(f"I can't see {what} here."); return "files: not found " + what
        if _clipboard([src], verb == "cut"):
            say(f"{'Cut' if verb == 'cut' else 'Copied'} {src.name}. Open the folder and say paste here.")
            return f"files: {verb} {src}"
        say("Sorry, I could not copy it."); return "files: clipboard failed"
    if re.fullmatch(r"paste( it| that| them| this)?( here| in here| there)?( please)?", t):
        hwnd, here = _folder()
        if not here:
            return None                                    # not in a folder: Ctrl+V as before
        out = _ps_sta("Add-Type -AssemblyName System.Windows.Forms; $c=[System.Windows.Forms.Clipboard];"
                      "$l=$c::GetFileDropList(); if($l.Count -eq 0){'EMPTY'; exit};"
                      "$e=5; try{$m=$c::GetData('Preferred DropEffect'); if($m){$e=$m.ReadByte()}}catch{};"
                      "'EFFECT ' + $e; $l | % { 'FILE ' + $_ }")
        srcs = [Path(x[5:].strip()) for x in out.splitlines() if x.startswith("FILE ")]
        if not srcs:
            if not hwnd:
                return None
            _keys(hwnd, 0x11, 0x56); say("Pasted."); return "files: ctrl+v into " + here
        cut = "EFFECT 2" in out
        done = []
        for src in srcs:
            if not src.exists():
                continue
            dst = _unique(Path(here) / src.name)
            if cut:
                shutil.move(str(src), str(dst))
            else:
                (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
            done.append(dst.name)
            import jarvis_power as _P                          # POWER_PATCH: "undo that"
            _P.moved(src, dst) if cut else _P.copied(dst)
        if cut and done:
            _ps_sta("Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.Clipboard]::Clear()")
        say(("Moved " if cut else "Pasted ") + (done[0] if len(done) == 1 else f"{len(done)} items") + " here."
            if done else "There was nothing to paste.")
        return "files: paste " + ", ".join(done) + " into " + here
    return None


def web(text, say):
    t = _clean(text)
    m = (re.match(r"^(?:go to|open)\s+(?:the\s+)?(.+?)(?:\.com|\.in|\.org)?\s+(?:and|then)\s+search(?: for)?\s+(.+)$", t)
         or re.match(r"^search(?: for)?\s+(.+?)\s+(?:on|in)\s+(?:the\s+)?(.+?)(?:\.com|\.in|\.org)?$", t))
    if m:
        site, q = (m.group(1), m.group(2)) if t.startswith(("go to", "open")) else (m.group(2), m.group(1))
        site = site.strip()
        url = SITES.get(site)
        if url is None and site in ("web", "internet", "net"):
            url = SITES["google"]
        if url is None:
            dom = site.replace(" ", "")
            url = "https://www.google.com/search?q=" + quote_plus("site:" + (dom if "." in dom else dom + ".com") + " ") + "{}"
        import webbrowser
        webbrowser.open(url.format(quote_plus(q)))
        say(f"Searching {q} on {site}.")
        return f"web: search {q!r} on {site}"
    if re.fullmatch(r"download( it| this| that| this file| the file| this video| now)?( please| now)?", t):
        h, title, exe = SCR.front_window()
        if not h or SCR.kind_of(title, exe) != "browser":
            say("Open the page with the download button first."); return "web: no browser"
        got = SCR.find_and_click(h, "download", 0.8)
        if got:
            say("Downloading. It will be in your Downloads folder."); return "web: clicked " + got
        say("I can't see a download button on this page."); return "web: no download button"
    return None


def handle(text, say=None):
    say = say or (lambda m: None)
    return files(text, say) or web(text, say)
