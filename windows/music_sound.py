"""STRING_V113: the sound of the string in the air: made from pure waves here on the laptop, no files, no internet.
A ringing note follows the string: stretch it and the pitch slides up, like bending a real string."""
import threading
import numpy as np

HZ = 48000
NAMES = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"]
SOUNDS = ("guitar", "electric guitar", "bass", "harp", "sitar", "piano", "organ", "violin", "flute", "music box", "synth", "drums")
# how each one starts (seconds), its knock at the start, notes lower, trembling, overdrive, echo
HOW = {"guitar": (.0015, .10, 0, 0, 0, 0), "electric guitar": (.0015, .06, 0, 0, 5, 1), "bass": (.002, .08, -12, 0, 0, 0), "harp": (.001, .03, 0, 0, 0, 0), "sitar": (.001, .08, 0, 0, 0, 0), "piano": (.002, .07, 0, 0, 0, 0),
       "organ": (.02, 0, 0, 0, 0, 0), "violin": (.07, 0, 0, .006, 0, 0), "flute": (.05, .03, 0, .003, 0, 0), "music box": (.0008, .02, 12, 0, 0, 0), "synth": (.012, 0, 0, 0, 0, 1)}


def freq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def name(midi):
    return f"{NAMES[midi % 12]}{midi // 12 - 1}"


def _parts(sound):
    """(times the pitch, loudness, how fast it fades) of every wave in the sound"""
    if sound == "guitar":
        n = np.arange(1, 15)
        return n * np.sqrt(1 + .00006 * n * n), np.abs(np.sin(n * np.pi * .21)) / n ** 1.05, .75 + .34 * n ** 1.15
    n = np.arange(1, 17); x = {
        "electric guitar": (n[:10], np.abs(np.sin(n[:10] * np.pi * .13)) / n[:10] ** .9, .45 + .12 * n[:10]),
        "bass": (n[:9], np.abs(np.sin(n[:9] * np.pi * .28)) / n[:9] ** 1.2, .7 + .45 * n[:9]),
        "harp": (n[:8], np.abs(np.sin(n[:8] * np.pi * .4)) / n[:8] ** 1.7, .7 + .55 * n[:8]),
        "sitar": (np.concatenate([n, [1.003]]), np.concatenate([1 / n ** .75, [.5]]), np.concatenate([.7 + .10 * n, [.6]])),
        "piano": (np.concatenate([n[:12] * np.sqrt(1 + .0004 * n[:12] ** 2), n[:4] * 1.0012]), np.concatenate([1 / n[:12] ** 1.45, .6 / n[:4] ** 1.45]), np.concatenate([.7 + .28 * n[:12], .35 + .2 * n[:4]])),
        "organ": (np.array([.5, 1, 1.5, 2, 3, 4, 6, 8]), np.array([.5, 1, .35, .8, .5, .4, .2, .2]), np.full(8, .75)),
        "violin": (n[:12], np.array([1, .75, .7, .5, .55, .3, .25, .2, .16, .1, .08, .05]), np.full(12, .8)),
        "flute": (n[:5], np.array([1, .28, .12, .04, .02]), np.full(5, .8)),
        "music box": (np.array([1, 2.0, 3.01, 5.4]), np.array([1, .12, .3, .16]), np.array([1.1, 1.8, 3.2, 7.0]))}.get(sound)
    if x:
        e = np.sqrt((x[1] ** 2).sum()); return x[0].astype(float), x[1] / e * (.42 if sound in ("organ", "violin", "flute", "electric guitar") else .8 if sound != "bass" else 1.0), x[2]
    n = np.arange(1, 11); a = 1 / n ** 1.25                       # synth: three saw-like voices, a little apart
    return np.concatenate([n, n * 1.0018, n * .9982, [.5]]), np.concatenate([a, a * .7, a * .7, [.9]]) * .55, np.concatenate([.55 + .1 * n] * 3 + [[.5]])


_drums = {}


def drum(midi):
    """a drum for every note: C kick, D snare, E and G toms, F stick, A hi-hat, B cymbal; made once"""
    k = "CCDDEFFGGAAB"[midi % 12]
    if k not in _drums:
        L = {"C": .35, "D": .28, "E": .45, "F": .08, "G": .35, "A": .10, "B": 1.4}[k]; t = np.arange(int(HZ * L)) / HZ; no = np.random.default_rng(3).normal(0, 1, len(t))
        thin = np.diff(np.diff(no, prepend=0), prepend=0) * .3
        if k in "CEG":
            f0, f1, g = {"C": (150, 48, 9), "E": (150, 95, 7), "G": (230, 150, 8)}[k]; x = np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t * 28)) / HZ) * np.exp(-t * g) * 1.7 + no * np.exp(-t * 300) * .3
        elif k == "D": x = no * np.exp(-t * 20) * .55 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 26) * .8
        elif k == "F": x = np.sin(2 * np.pi * 1700 * t) * np.exp(-t * 90) * 1.1
        else: x = thin * np.exp(-t * (60 if k == "A" else 4)) * (1.0 if k == "A" else .7)
        x[-200:] *= np.linspace(1, 0, 200); _drums[k] = x
    return _drums[k]


class Drum:
    def __init__(self, midi, loud, key=0, wait=0):
        self.key, self.x, self.t, self.loud, self.end, self.sound = key, drum(midi), -wait, loud, False, "drums"

    def make(self, n):
        out = np.zeros(n); a, b = max(0, self.t), min(len(self.x), self.t + n)
        if b > a:
            out[a - self.t:b - self.t] = self.x[a:b] * self.loud
        self.t += n
        return out

    def dead(self):
        return self.t >= len(self.x)


class Voice:
    def __init__(self, midi, loud, sound, key=0, wait=0):
        self.key, self.wait = key, wait                              # which string; how many samples until it is touched
        self.r, self.a, self.d = _parts(sound); self.up, knock, lower, self.shake, self.drive, _ = HOW[sound]
        self.f = self.goal = freq(midi + lower); self.sound, self.loud = sound, loud
        self.ph = np.zeros(len(self.r)) if sound != "synth" else np.random.default_rng(1).uniform(0, 6.28, len(self.r))
        self.env = self.a * loud; self.t = 0; self.out = 1.0; self.end = False
        self.hit = np.random.default_rng(2).normal(0, 1, int(HZ * .012)) * np.linspace(1, 0, int(HZ * .012)) ** 2 * knock * loud

    def make(self, n):
        if self.wait >= n:
            self.wait -= n; return np.zeros(n)
        if self.wait:
            w, self.wait = self.wait, 0; return np.concatenate([np.zeros(w), self.make(n - w)])
        k = np.arange(1, n + 1) / n
        f1 = self.goal + (self.f - self.goal) * np.exp(-n / HZ / .035)      # slides to the new note in about 0.1 s
        f = self.f + (f1 - self.f) * k; self.f = f1
        if self.shake:                                             # the trembling of a violin, it comes in slowly
            s = (self.t + np.arange(n)) / HZ; f = f * (1 + self.shake * np.minimum(1, s / .5) * np.sin(2 * np.pi * 5.6 * s))
        run = np.cumsum(f) * (2 * np.pi / HZ)
        low = self.d * (.6 + .4 * min(4.0, f1 / 330))                # high notes fade sooner
        e1 = self.env * np.exp(-low * n / HZ)
        ok = self.r * f1 < 15000
        env = self.env[ok, None] + (e1 - self.env)[ok, None] * k[None]
        x = (np.sin(self.ph[ok, None] + self.r[ok, None] * run[None]) * env).sum(0)
        self.ph = (self.ph + self.r * run[-1]) % (2 * np.pi); self.env = e1
        if self.drive:
            x = np.tanh(x * self.drive) * .38
        up = self.up                                                 # no click at the start
        if self.t < HZ * up:
            x *= np.minimum(1, (self.t + np.arange(n)) / (HZ * up))
        if self.t < len(self.hit):
            h = self.hit[self.t:self.t + n]; x[:len(h)] += h
        if self.end:
            o = max(0.0, self.out - n / HZ / .09); x *= self.out + (o - self.out) * k; self.out = o
        self.t += n
        return x

    def dead(self):
        return self.out <= 0 or self.env.max() < 2e-4


class Player:
    def __init__(self):
        self.lock, self.v, self.sound, self.level = threading.Lock(), [], "guitar", 0.0
        self.room = [(int(HZ * s), g) for s, g in ((.0297, .22), (.0411, .20), (.0533, .17))]
        self.buf = np.zeros(HZ); self.at = 0; self.st = None

    def pluck(self, midi, loud=.8, key=0, wait=0.0):
        """key = the string: only its own old note makes way, the others ring on. wait = seconds, so a strum rolls over the strings"""
        with self.lock:
            for v in self.v:
                v.end = v.end or v.key == key
            self.v = self.v[-15:] + [Drum(midi, loud, key, int(wait * HZ)) if self.sound == "drums" else Voice(midi, loud, self.sound, key, int(wait * HZ))]

    def slide(self, midi):
        with self.lock:
            if self.v and not self.v[-1].end:
                self.v[-1].goal = freq(midi)

    def mute(self):
        with self.lock:
            for v in self.v:
                v.end = True

    def block(self, n):
        with self.lock:
            x = np.zeros(n)
            for v in self.v:
                x += v.make(n)
            self.v = [v for v in self.v if not v.dead()]
            echo = HOW.get(self.v[-1].sound if self.v else self.sound, (0,) * 6)[5]
        i = (self.at + np.arange(n)) % HZ                          # a small room; synth and electric guitar also get an echo
        wet = sum(self.buf[(i - d) % HZ] * g for d, g in self.room)
        self.buf[i] = x + wet * .72 + (self.buf[(i - int(HZ * .31)) % HZ] * .28 if echo else 0)
        self.at = (self.at + n) % HZ
        y = np.tanh((x + wet * .5 + (self.buf[(i - int(HZ * .31)) % HZ] * .3 if echo else 0)) * .42)
        self.level = max(float(np.abs(y).max()), self.level * .9)
        return y.astype(np.float32)

    def start(self):
        import sounddevice as sd
        def cb(out, n, t, status):
            out[:] = self.block(n)[:, None]
        last = None
        for api in ("Windows WASAPI", None):                       # WASAPI: the shortest way to the loudspeaker
            try:
                dev = next(h["default_output_device"] for h in sd.query_hostapis() if h["name"] == api) if api else None
                ex = sd.WasapiSettings(auto_convert=True) if api else None
                self.st = sd.OutputStream(samplerate=HZ, channels=2, dtype="float32", device=dev, latency="low", blocksize=480, extra_settings=ex, callback=cb)
                self.st.start(); return self.st.latency
            except Exception as e:
                last = e
        raise last

    def stop(self):
        if self.st:
            self.st.stop(); self.st.close(); self.st = None
