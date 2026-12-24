"""PHONE VERSION v5: moves the phone brain into jarvis_core.js (fixed voice, memory, reminders,
alarm, deadlines, briefing, alerts, study mode), adds the MODES panel and the green study theme.
Backs up the whole JARVIS_GitHub folder first."""
import shutil, time
from pathlib import Path

GH = Path(r"E:\JARVIS\JARVIS_GitHub")
SRC = Path(r"E:\JARVIS\JARVIS\interface")
STAMP = time.strftime("%Y%m%d_%H%M%S")
idx = GH / "index.html"
t = idx.read_text(encoding="utf-8")
if "jarvis_core.js" in t:
    raise SystemExit("already patched")
shutil.copytree(GH, GH.parent / f"JARVIS_GitHub_backup_{STAMP}")


def rep(a, b, s=None):
    global t
    assert t.count(a) == 1, f"not found once: {a[:70]!r}"
    t = t.replace(a, b)


# --- styles: one accent colour variable so study mode can turn everything green ---
head, rest = t.split("</style>", 1)
for old, var in (("255,45,61", "--acc"), ("120,10,22", "--dk1"), ("45,8,16", "--dk2"), ("140,10,25", "--dk3"), ("20,6,12", "--dk4")):
    head = head.replace(old, f"var({var})")
head = head.replace(":root{color-scheme:dark;", ":root{color-scheme:dark;--acc:255,45,61;--dk1:120,10,22;--dk2:45,8,16;--dk3:140,10,25;--dk4:20,6,12;", 1)
t = head + "</style>" + rest

# --- MODES panel replaces the decorative NEURAL STATUS panel ---
a = t.index('<div class="pnl"><div class="ph">NEURAL STATUS</div>')
b = t.index('<div class="pnl"><div class="ph">AUDIO SPECTRUM')
t = t[:a] + '<div class="pnl"><div class="ph">MODES // CHANGE BY VOICE</div><div class="pb" id="modes"></div></div>\n    ' + t[b:]

# --- inline script: shared globals, no decorative waves, accent-coloured HUD ---
rep("<script>\n{\nconst $ = id", '<script>\nlet ACC = "255,45,61";\nconst $ = id')
rep('    wave($("w1"), T, "#4fe3ff", 0); wave($("w2"), T, "#ff4b57", 1); wave($("w3"), T, "#4fe3ff", 2); wave($("w4"), T, "#4fe3ff", 3);\n', "")
rep('red = "rgba(255,45,61,"', 'red = "rgba(" + ACC + ","')
s0 = t.index("<script>\nlet ACC")
s1 = t.index("</script>", s0)
body = t[s0:s1].replace('"#ff2d3d"', '("rgb(" + ACC + ")")')
cut = body.index("/* ---------------- the pet inside the sphere")
body = body[:cut].rstrip() + "\n"
t = t[:s0] + body + ('</script>\n<script src="study_board.js?v=%s"></script>\n<script src="jarvis_core.js?v=%s"></script>' % (STAMP, STAMP)) + t[s1 + len("</script>"):]
idx.write_text(t, encoding="utf-8")

shutil.copy2(SRC / "study_board.js", GH / "study_board.js")
shutil.copy2(SRC / "pet.html", GH / "pet.html")
print("phone v5 patched; backup:", f"JARVIS_GitHub_backup_{STAMP}")
