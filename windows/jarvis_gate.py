"""OWNERLINK_V1: JARVIS belongs to the owner's phone.

The first phone that is connected becomes the owner of this JARVIS. From then on
  - another phone can only be connected when the owner's phone says Allow, and
  - on a computer where JARVIS never ran, it starts only when the owner's phone says Allow.
Questions and answers are locked with the key that only this drive and the owner's phone have (AES-GCM).
No phone, no internet, no answer = no. This file also runs before JARVIS itself (sitecustomize), so it uses little."""
import base64, ctypes, hashlib, hmac, json, os, threading, time, uuid
from pathlib import Path

RELAY = "https://ntfy.sh/"
UA = {"User-Agent": "JarvisAssistant/1.0"}
WAIT = 90


def topic(key, way):
    return "jv" + hmac.new(key, ("topic " + way).encode(), hashlib.sha256).hexdigest()[:40]


def lock(key, way, data):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    iv = os.urandom(12)
    body = dict(data, m=uuid.uuid4().hex, t=int(time.time() * 1000))
    return base64.b64encode(iv + AESGCM(key).encrypt(iv, json.dumps(body).encode(), way.encode())).decode()


def unlock(key, way, text):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    raw = base64.b64decode(text, validate=True)
    return json.loads(AESGCM(key).decrypt(raw[:12], raw[12:], way.encode()))


def clean(s, n=40):
    return " ".join("".join(c if c.isalnum() or c in " ._-" else " " for c in str(s or "")).split())[:n]


def ask(key, kind, name, secs=WAIT, relay=None):
    """Asks the owner's phone. True = allowed, False = refused or no answer, None = the question could not be sent."""
    import requests
    relay, q = relay or RELAY, uuid.uuid4().hex
    since = None
    for w in (0, 2, 4):
        time.sleep(w)
        try:
            r = requests.post(relay + topic(key, "pc"), data=lock(key, "pc", {"k": "ask", "c": q, "kind": kind, "name": clean(name)}), timeout=10, headers=UA)
            if r.status_code == 200:
                since = str(int(r.json()["time"])); break
        except (requests.RequestException, ValueError, KeyError):
            pass
    if since is None:
        return None
    end = time.time() + secs
    while time.time() < end:
        try:
            with requests.get(relay + topic(key, "ph") + "/json", params={"since": since}, stream=True, timeout=(10, max(1, end - time.time())), headers=UA) as r:
                for line in r.iter_lines(chunk_size=1):
                    if time.time() > end:
                        return False
                    try:
                        e = json.loads(line)
                        if e.get("event") != "message":
                            continue
                        m = unlock(key, "ph", e.get("message", ""))
                    except Exception:
                        continue
                    if m.get("k") in ("allow", "deny") and hmac.compare_digest(str(m.get("text")).encode(), q.encode()):
                        return m["k"] == "allow"
        except requests.RequestException:
            pass
        time.sleep(min(1.5, max(0, end - time.time())))
    return False


# ------------------------------------------------------------------ which computers may run JARVIS
def computer():
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
        return hashlib.sha256(("JARVIS-" + winreg.QueryValueEx(k, "MachineGuid")[0]).encode()).hexdigest()


def allowed(folder, code):
    f = Path(folder) / "allowed_computers.txt"
    return f.is_file() and code in {x.split("#")[0].strip() for x in f.read_text(encoding="utf-8").splitlines()}


def allow(folder, code, name):
    if allowed(folder, code):
        return
    f = Path(folder) / "allowed_computers.txt"
    old = f.read_text(encoding="utf-8").rstrip() if f.is_file() else "# Computers allowed to run JARVIS (one code per line)."
    tmp = f.with_suffix(".tmp")
    tmp.write_text(old + "\n" + code + "  # " + clean(name) + "\n", encoding="utf-8")
    os.replace(tmp, f)


def _tell(text, secs):
    threading.Thread(target=lambda: ctypes.windll.user32.MessageBoxTimeoutW(None, text, "JARVIS", 0x40040, 0, int(secs * 1000)), daemon=True).start()


def door(folder, code, asker=ask, tell=_tell):
    """JARVIS was started on a computer it does not know. True = the owner's phone said Allow."""
    folder = Path(folder)
    try:
        key = base64.b64decode(json.loads((folder / "phone_link.json").read_text(encoding="utf-8"))["key"])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    if len(key) != 32:
        return False
    k32, state = ctypes.windll.kernel32, folder / "gate_state.json"
    k32.CreateMutexW.restype = ctypes.c_void_p
    m = ctypes.c_void_p(k32.CreateMutexW(None, False, "JarvisOwnerGate"))
    k32.WaitForSingleObject(m, (WAIT + 40) * 1000)                # JARVIS and the pet start together: the phone is asked once
    try:
        if allowed(folder, code):
            return True
        try:
            if 0 <= time.time() - json.loads(state.read_text(encoding="utf-8"))["no"] < 60:
                return False
        except (OSError, ValueError, KeyError, TypeError):
            pass
        name = os.environ.get("COMPUTERNAME") or "a computer"
        tell("This JARVIS belongs to its owner.\n\nI asked the owner's phone. JARVIS starts as soon as you press Allow there.", WAIT)
        yes = asker(key, "computer", name)
        if yes:
            allow(folder, code, name)
            return True
        state.write_text(json.dumps({"no": time.time()}), encoding="utf-8")
        tell("JARVIS stays closed: " + ("there is no internet here, so I could not ask the owner's phone." if yes is None else "the owner's phone did not allow this computer."), 8)
        time.sleep(8 if tell is _tell else 0)
        return False
    finally:
        k32.ReleaseMutex(m)
