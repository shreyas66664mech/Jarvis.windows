"""Stop room noise from being taken as commands (the guest-mode "mic stops" bug).
- While the dashboard listens, the noise level is measured all the time, and a
  recording only starts on real, longer speech.
- Recordings with less than ~0.5 s of speech are thrown away; listening goes on.
- Empty answers from Gemini ("Respond to this.") are ignored silently.
- "Not my owner" is only spoken when real words were heard, not for noise.
Makes a backup first.
"""
import shutil, time
from pathlib import Path

p = Path(__file__).resolve().parent / "jarvis_desktop_test.py"
t = p.read_text(encoding="utf-8")
if "SPEECH_FILTER_PATCH" in t:
    raise SystemExit("already patched")

OLD_WAIT = '''    winsound.Beep(1000, 150)
    limit = max(120, noise * 2.5)
    before = deque(maxlen=8)
    loud_count = 0

    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16") as mic:
        while True:
            if stop_event.is_set():
                return ("stop", None)
            try:
                return ("typed", commands.get_nowait())
            except queue.Empty:
                pass

            frame = mic.read(1280)[0][:, 0].copy()
            before.append(frame)
            loud_count = loud_count + 1 if loud(frame) > limit else 0
            if loud_count >= 2:
                break

        chunks = list(before)
        _stt_begin()
        for early in chunks:
            _stt_feed(early)
        quiet = 0
        for _ in range(150):
            frame = mic.read(1280)[0][:, 0].copy()
            chunks.append(frame)
            _stt_feed(frame)
            quiet = 0 if loud(frame) > limit else quiet + 1
            if quiet > 12:
                break

    _stt_end()
    _remember_pcm(chunks)
'''
NEW_WAIT = '''    # SPEECH_FILTER_PATCH: adaptive noise level + ignore short noises
    winsound.Beep(1000, 150)
    levels = deque([max(40.0, noise)] * 10, maxlen=60)

    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16") as mic:
        while True:
            before = deque(maxlen=8)
            loud_count = 0
            while True:
                if stop_event.is_set():
                    return ("stop", None)
                try:
                    return ("typed", commands.get_nowait())
                except queue.Empty:
                    pass

                frame = mic.read(1280)[0][:, 0].copy()
                before.append(frame)
                lv = loud(frame)
                limit = max(200.0, float(np.median(levels)) * 3.0)
                if lv > limit:
                    loud_count += 1
                else:
                    loud_count = 0
                    levels.append(lv)
                if loud_count >= 3:
                    break

            chunks = list(before)
            _stt_begin()
            for early in chunks:
                _stt_feed(early)
            quiet = 0
            speech_frames = loud_count
            for _ in range(150):
                frame = mic.read(1280)[0][:, 0].copy()
                chunks.append(frame)
                _stt_feed(frame)
                if loud(frame) > limit:
                    quiet = 0
                    speech_frames += 1
                else:
                    quiet += 1
                if quiet > 12:
                    break
            _stt_end()
            if speech_frames >= 6:      # at least ~0.5 s of real speech
                break
            log_error(f"DIAG: ignored a short noise ({speech_frames} loud frames)")

    _remember_pcm(chunks)
'''

edits = [
    (OLD_WAIT, NEW_WAIT),
    ('''                    heard = str(cmd.get("heard") or "").strip()
''',
     '''                    heard = str(cmd.get("heard") or "").strip()
                    if re.sub(r"[^a-z ]", "", heard.casefold()).strip() in {
                            "", "respond to this", "the user said", "silence", "noise",
                            "no speech", "inaudible", "unclear"}:
                        log_error("DIAG: nothing understandable was heard; ignored")
                        bridge.update_state(status="SYSTEM ACTIVE // LISTENING")
                        continue
'''),
    ('''                        say_not_owner()
                        continue
''',
     '''                        if len(LOCAL_STT.get("text", "").split()) >= 2:
                            say_not_owner()
                        continue
'''),
]
for a, b in edits:
    if t.count(a) != 1:
        raise SystemExit("could not find: " + a[:70])
    t = t.replace(a, b)

backup = p.with_name(f"jarvis_desktop_test_before_speech_filter_{time.strftime('%Y%m%d_%H%M%S')}.py")
shutil.copy2(p, backup)
p.write_text(t, encoding="utf-8")
print("patched; backup:", backup.name)
