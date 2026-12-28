"""CALL_PATCH: gives the phone and the laptop the same secret key over the USB cable. The key is never shown."""
import base64, json, os, subprocess, sys
from pathlib import Path
B = Path(__file__).resolve().parent
ADB = str(B.parent / "android_tools" / "platform-tools" / "adb.exe")
F = B / "phone_link.json"
key = json.loads(F.read_text(encoding="utf-8"))["key"] if F.exists() else base64.b64encode(os.urandom(32)).decode()
r = subprocess.run([ADB, "shell", "am", "broadcast", "-n", "com.shreyas.jarvis/.TestReceiver", "--es", "link", key], capture_output=True, text=True, timeout=30)
if "linked" not in r.stdout:
    sys.exit("The phone did not answer. Is it plugged in, unlocked, and is the new JARVIS installed?")
F.write_text(json.dumps({"key": key}), encoding="utf-8")
print("The phone and the laptop are linked.")
