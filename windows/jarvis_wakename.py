"""NAMES_PATCH: hears "hey <new name>" the way the wake model hears "hey jarvis".
The wake model turns sound into 96 numbers every 0.08 s (it does that anyway). From these numbers a very small model learns the new name,
from voices that say it on this computer (Windows voices, and the speech service JARVIS already speaks with, when there is internet).
Nothing is played aloud and the owner's voice is not used or stored. models/names/other_words.npz = ordinary sentences that must not wake it."""
import asyncio, base64, os, subprocess
from pathlib import Path
import numpy as np

BASE = Path(__file__).resolve().parent
OTHER = BASE / "models" / "names" / "other_words.npz"
FILE = BASE / "names_ear.npz"
PART = BASE / "names_ear_part.mp3"
K = 10                                       # 10 steps = the last 1.5 seconds
EDGE = ("en-IN-PrabhatNeural", "en-IN-NeerjaNeural", "en-IN-NeerjaExpressiveNeural", "kn-IN-GaganNeural", "en-US-GuyNeural", "en-US-JennyNeural",
        "en-US-AriaNeural", "en-US-ChristopherNeural", "en-GB-RyanNeural", "en-GB-SoniaNeural")


def features(cpu=2):
    from openwakeword.utils import AudioFeatures
    return AudioFeatures(inference_framework="onnx", ncpu=cpu)


def mp3(path):
    """16 kHz sound of an mp3 file, by Windows itself"""
    import cv2
    c = cv2.VideoCapture(str(path), cv2.CAP_MSMF, [cv2.CAP_PROP_AUDIO_STREAM, 0, cv2.CAP_PROP_VIDEO_STREAM, -1,
                                                   cv2.CAP_PROP_AUDIO_DATA_DEPTH, cv2.CV_16S, cv2.CAP_PROP_AUDIO_SAMPLES_PER_SECOND, 16000])
    b, out = int(c.get(cv2.CAP_PROP_AUDIO_BASE_INDEX)), []
    while c.grab():
        out.append(c.retrieve(None, b)[1].reshape(-1).copy())
    c.release()
    return np.concatenate(out).astype(np.int16) if out else np.zeros(0, np.int16)


def windows_voices(name):
    """the voices of Windows say it into memory (never aloud, no files)"""
    script = ("Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;$n=$env:JN_NAME;"
              "$f=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000,[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono);"
              "foreach($v in $s.GetInstalledVoices()){if($v.VoiceInfo.Culture.Name -like 'en*'){foreach($t in \"Hey $n\",\"Hey $n!\",\"Hey, $n.\",\"Okay $n\"){foreach($r in -4,-2,0,1,3){"
              "$m=New-Object System.IO.MemoryStream;$s.SelectVoice($v.VoiceInfo.Name);$s.Rate=$r;$s.SetOutputToAudioStream($m,$f);$s.Speak($t);$s.SetOutputToNull();"
              "[Console]::Out.WriteLine([Convert]::ToBase64String($m.ToArray()))}}}};$s.Dispose()")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", script], env=dict(os.environ, JN_NAME=name), timeout=90,
                           creationflags=0x08000000, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        return [d for d in (np.frombuffer(base64.b64decode(x), np.int16) for x in r.stdout.split()) if len(d) > 4000]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def edge_voices(name, voices=EDGE):
    """the same speech service JARVIS speaks with; nothing without internet"""
    got = []
    try:
        import edge_tts

        async def one(v, text, rate, s):
            async with s:
                try:
                    async def read():
                        return b"".join([c["data"] async for c in edge_tts.Communicate(text, v, rate=rate).stream() if c["type"] == "audio"])
                    got.append(await asyncio.wait_for(read(), 15))
                except Exception:
                    pass

        async def go():
            s = asyncio.Semaphore(6)
            jobs = [(v, t, r) for v in voices for t, r in ((f"Hey {name}", "+0%"), (f"Hey {name}!", "+25%"), (f"Okay {name}", "+10%"), (f"Hey {name}.", "-15%"))]
            await asyncio.wait_for(asyncio.gather(*[one(v, t, r, s) for v, t, r in jobs]), 60)
        asyncio.run(go())
    except Exception:
        pass
    out = []
    try:                                                          # one small file, used again and again
        for raw in got:
            PART.write_bytes(raw)
            out.append(mp3(PART))
    except Exception:
        pass
    try:
        PART.unlink(missing_ok=True)
    except OSError:
        pass
    return [d for d in out if len(d) > 4000]


def _speed(d, k):
    n = int(len(d) / k)
    return np.interp(np.arange(n) * k, np.arange(len(d)), d)


def _trim(d):
    i = np.where(np.abs(d.astype(np.int32)) > 400)[0]
    return d[i[0]:i[-1] + 1] if len(i) else d


def windows_of(e):
    return np.lib.stride_tricks.sliding_window_view(e, K, axis=0).transpose(0, 2, 1).reshape(len(e) - K + 1, -1) if len(e) >= K else np.zeros((0, K * 96), np.float32)


def sound_steps(af, x, rng):
    y = np.concatenate([np.zeros(24000), x, np.zeros(9600)]) + rng.normal(0, rng.choice([8, 40, 120]), len(x) + 33600)
    return af._get_embeddings(y.clip(-32768, 32767).astype(np.int16)).reshape(-1, 96).astype(np.float32)


def other_words(sounds, af=None):
    """makes other_words.npz (done once, by the maker of JARVIS)"""
    af, rng, seq = af or features(4), np.random.default_rng(0), []
    for d in sounds:
        for k in ((.88, 1.1) if len(sounds) < 900 else (1.0,)):
            seq.append(sound_steps(af, _speed(d.astype(float), k) * rng.uniform(.3, 1.2), rng)[8:])
    OTHER.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OTHER, x=np.concatenate(seq).astype(np.float16), n=np.array([len(s) for s in seq]))


def train(name, sounds, af=None, steps=220):
    """(mu, sd, weights, bias, limit)"""
    af, rng, P, Q = af or features(), np.random.default_rng(0), [], []
    for d in sounds:
        d = _trim(d).astype(float)
        for k in (.86, 1, 1.16):
            x = _speed(d, k) * rng.uniform(.3, 2.2)
            w = windows_of(sound_steps(af, x, rng))
            end = int((24000 + len(x)) / 1280) - 9 - K + 1       # the window that closes with the end of the name
            P += [w[j] for j in range(end, end + 4) if 0 <= j < len(w)]
            Q += [w[j] for j in range(0, max(0, end - 4), 2)]
    with np.load(OTHER) as z:
        x, n = z["x"].astype(np.float32), z["n"]
    a, own = 0, []
    for c in n:
        own.append(windows_of(x[a:a + c])); a += c
    O = np.concatenate(own)
    P, Q = np.array(P, np.float32), np.concatenate([np.array(Q, np.float32), O])
    X = np.concatenate([P, Q]); mu, sd = X.mean(0), X.std(0) + 1e-3
    X -= mu; X /= sd
    y = np.r_[np.ones(len(P)), np.zeros(len(Q))].astype(np.float32)
    s = np.where(y > 0, .5 / len(P), .5 / len(Q)).astype(np.float32)
    W, b = np.zeros(X.shape[1], np.float32), 0.0
    m, v = np.zeros_like(W), np.zeros_like(W)
    for i in range(1, steps + 1):
        r = (1 / (1 + np.exp(-(X @ W + b))) - y) * s
        g = X.T @ r + 2e-4 * W
        m = .9 * m + .1 * g; v = .999 * v + .001 * g * g
        W -= .003 * (m / (1 - .9 ** i)) / (np.sqrt(v / (1 - .999 ** i)) + 1e-8); b -= .05 * float(r.sum())
    top = np.sort(X[len(P):] @ W + b)
    limit = float(np.clip(top[int(len(top) * .9995)], 2.5, 4.5))
    return mu, sd, W, b, limit


def learn(name, voices=EDGE, sounds=None):
    """makes names_ear.npz for this name; True when it is ready"""
    if not OTHER.exists():
        return False
    sounds = sounds or windows_voices(name) + edge_voices(name, voices)
    if len(sounds) < 8:
        return False
    mu, sd, W, b, limit = train(name, sounds)
    tmp = FILE.with_name("names_ear_new.npz")
    np.savez_compressed(tmp, name=np.array(name), mu=mu.astype(np.float32), sd=sd.astype(np.float32), w=W, b=np.array([b, limit], np.float32))
    os.replace(tmp, FILE)
    return True


class Model:
    def __init__(self, name):
        with np.load(FILE) as z:
            if str(z["name"]) != name:
                raise ValueError("another name")
            self.w = (z["w"] / z["sd"]).astype(np.float32)
            self.b = float(z["b"][0]) - float((z["mu"] * self.w).sum())
            self.limit = float(z["b"][1])
        self.last = -9.0

    def score(self, steps):
        """steps: the last K rows of 96 numbers"""
        return float(np.asarray(steps, np.float32).reshape(-1) @ self.w + self.b)

    def hear(self, steps):
        s = self.score(steps)
        hit = s > self.limit and self.last > self.limit * .5 or s > self.limit + 1.5
        self.last = s
        return hit
