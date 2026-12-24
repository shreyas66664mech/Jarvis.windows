"""Faster JARVIS start-up.
1. Skip sklearn (openwakeword imports it only for training custom models).
2. Load the "Hey Jarvis" wake model in the background while the window opens.
3. Shorter "ready" announcement so listening starts sooner.
Makes a backup first.
"""
import shutil, time
from pathlib import Path

p = Path(__file__).resolve().parent / "jarvis_desktop_test.py"
t = p.read_text(encoding="utf-8")
if "FAST_START_PATCH" in t:
    raise SystemExit("already patched")

edits = [
    ("from openwakeword.model import Model\n",
     "# FAST_START_PATCH: openwakeword pulls in sklearn only for training; skip it.\n"
     "import types as _types\n"
     "_m = _types.ModuleType('openwakeword.custom_verifier_model'); _m.train_custom_verifier = None\n"
     "sys.modules.setdefault('openwakeword.custom_verifier_model', _m)\n"
     "from openwakeword.model import Model\n"
     "_WAKE = {}\n"
     "def _wake_preload():\n"
     "    try:\n"
     "        _WAKE['model'] = Model(wakeword_models=['hey_jarvis'], inference_framework='onnx')\n"
     "    except Exception as _e:\n"
     "        _WAKE['error'] = _e\n"
     "_WAKE_THREAD = threading.Thread(target=_wake_preload, daemon=True)\n"
     "_WAKE_THREAD.start()\n"),
    ("""            wake = Model(
                wakeword_models=["hey_jarvis"],
                inference_framework="onnx"
            )
""",
     """            _WAKE_THREAD.join()
            wake = _WAKE.get("model") or Model(
                wakeword_models=["hey_jarvis"],
                inference_framework="onnx"
            )
"""),
    ('''                "JARVIS is ready. Say Hey Jarvis.",''', '''                "JARVIS online.",'''),
]
for a, b in edits:
    if t.count(a) != 1:
        raise SystemExit("could not find: " + a[:60])
    t = t.replace(a, b)

backup = p.with_name(f"jarvis_desktop_test_before_fast_start_{time.strftime('%Y%m%d_%H%M%S')}.py")
shutil.copy2(p, backup)
p.write_text(t, encoding="utf-8")
print("patched; backup:", backup.name)
