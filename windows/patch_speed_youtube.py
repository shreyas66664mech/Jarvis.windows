"""Quicker actions + no location pop-up.
- YouTube: no extra "Searching YouTube..." / "Opening the requested video." speech
  (JARVIS already said its reply), so it is back to listening seconds sooner.
- Gemini sometimes copied our "Respond to this." into what it heard; removed.
- Dashboard weather uses the internet connection's rough location instead of
  asking for Windows location permission (no more "This file wants to know your location").
Makes backups first.
"""
import shutil, time
from pathlib import Path

BASE = Path(__file__).resolve().parent
STAMP = time.strftime("%Y%m%d_%H%M%S")


def patch(path, edits, marker):
    raw = path.read_bytes()
    crlf = b"\r\n" in raw
    bom = raw.startswith(b"\xef\xbb\xbf")
    t = raw.decode("utf-8-sig").replace("\r\n", "\n")
    if marker in t:
        print(path.name, "already patched"); return
    for a, b in edits:
        if t.count(a) != 1:
            raise SystemExit(f"{path.name}: could not find: {a[:70]!r}")
        t = t.replace(a, b)
    shutil.copy2(path, path.with_name(f"{path.stem}_before_speed_youtube_{STAMP}{path.suffix}"))
    if crlf:
        t = t.replace("\n", "\r\n")
    path.write_bytes((("\ufeff" if bom else "") + t).encode("utf-8"))
    print(path.name, "patched")


patch(BASE / "jarvis_desktop_test.py", [
    ('''    if str(lang).startswith("kn"):
        speak("ಯೂಟ್ಯೂಬ್‌ನಲ್ಲಿ ಹುಡುಕುತ್ತಿದ್ದೇನೆ.", "kn-IN")
    else:
        speak("Searching YouTube for " + target)

    video = first_video(target)
''',
     '''    # SPEED_YOUTUBE_PATCH: JARVIS already spoke its reply; no extra talking here.
    video = first_video(target)
'''),
    ('''        open_url(url)

        if str(lang).startswith("kn"):
            speak("ನೀವು ಕೇಳಿದ ವೀಡಿಯೊವನ್ನು ತೆರೆಯುತ್ತಿದ್ದೇನೆ.", "kn-IN")
        else:
            speak("Opening the requested video.")
''',
     '''        open_url(url)
'''),
    ('''                             "Respond to this."],''',
     '''                             "Reply with the JSON object only."],'''),
    ('''                    heard = str(cmd.get("heard") or "").strip()
''',
     '''                    heard = re.sub(r"\\s*(respond to this|reply with the json object only)\\.?\\s*$", "",
                                   str(cmd.get("heard") or "").strip(), flags=re.I).strip()
'''),
], "SPEED_YOUTUBE_PATCH")

patch(BASE / "interface" / "index_native_test.html", [
    ('''function weather(){ navigator.geolocation?.getCurrentPosition(async p=>{ try{
  const r=await(await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${p.coords.latitude}&longitude=${p.coords.longitude}&current=temperature_2m,weather_code,relative_humidity_2m`)).json();''',
     '''/* SPEED_YOUTUBE_PATCH: rough location from the internet connection, no permission pop-up */
function weather(){ fetch("https://get.geojs.io/v1/ip/geo.json").then(x=>x.json()).then(async g=>{ const p={coords:{latitude:g.latitude,longitude:g.longitude}}; try{
  const r=await(await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${p.coords.latitude}&longitude=${p.coords.longitude}&current=temperature_2m,weather_code,relative_humidity_2m`)).json();'''),
    ('''}catch{ $("wx").textContent="WEATHER // OFFLINE"; } }, ()=>{ $("wx").textContent="WEATHER // LOCATION OFF"; }); }''',
     '''}catch{ $("wx").textContent="WEATHER // OFFLINE"; } }).catch(()=>{ $("wx").textContent="WEATHER // OFFLINE"; }); }'''),
], "SPEED_YOUTUBE_PATCH")
