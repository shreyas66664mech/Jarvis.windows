"""packs JARVIS_for_Mac.zip; the start file must stay executable on a Mac"""
import zipfile
from pathlib import Path
D = Path(__file__).resolve().parent
with zipfile.ZipFile(D / "JARVIS_for_Mac.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for name in ("Start JARVIS for Mac.command", "jarvis_mac.py", "jarvis_bar.js", "bar_view.js", "README.txt"):
        i = zipfile.ZipInfo("JARVIS for Mac/" + name, (2026, 12, 28, 13, 0, 0))
        i.create_system, i.compress_type = 3, zipfile.ZIP_DEFLATED
        i.external_attr = (0o100755 if not name.endswith(".txt") else 0o100644) << 16
        z.writestr(i, (D / name).read_bytes().replace(b"\r\n", b"\n"))
