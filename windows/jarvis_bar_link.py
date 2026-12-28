"""BAR_V112: the small shared memory between JARVIS, the pet and the bar at the top of the screen.
Nothing is written to the drive and nothing leaves this computer."""
import json, mmap, struct, time

SIZE = 32768


class Slot:
    """One writer, many readers: [counter][length][json]. An odd counter means: being written."""

    def __init__(self, name):
        self.m = mmap.mmap(-1, SIZE, tagname=name)
        self.n = struct.unpack_from("I", self.m, 0)[0] & ~1

    def put(self, data):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        if len(raw) > SIZE - 8:
            return False
        self.n = (self.n + 2) & 0xFFFFFFFE
        struct.pack_into("I", self.m, 0, self.n | 1)
        struct.pack_into("I", self.m, 4, len(raw))
        self.m[8:8 + len(raw)] = raw
        struct.pack_into("I", self.m, 0, self.n)
        return True

    def get(self):
        for _ in range(4):
            a, size = struct.unpack_from("II", self.m, 0)
            if a & 1 or not 0 < size <= SIZE - 8:
                if a == 0:
                    return {}
                continue
            raw = self.m[8:8 + size]
            if struct.unpack_from("I", self.m, 0)[0] == a:
                try:
                    return json.loads(raw.decode("utf-8"))
                except ValueError:
                    pass
        return {}


def state(test=False):
    return Slot("JarvisBarStateTest" if test else "JarvisBarState")


def pet(test=False):
    return Slot("JarvisPetSpotTest" if test else "JarvisPetSpot")


# one clock for the pet and the bar, in seconds after "Hey Jarvis"
RING_IN, DIVE_A, DIVE_B, RING_OUT, FLY_A, FLY_B, OPEN_B = 0.45, 0.40, 0.80, 1.05, 0.85, 1.35, 1.70
# and after "go"
SHUT_B, BACK_B, RING2_A, OUT_A, OUT_B, RING2_B = 0.30, 0.75, 0.55, 0.85, 1.25, 1.60


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def fresh(s):
    return bool(s) and abs(time.time() - s.get("t", 0)) < 2.0


def pet_scale(s, now=None):
    """How big the pet is now: 1 = normal, 0 = inside the circle."""
    if not fresh(s) or s.get("dash"):
        return 1.0
    now = now or time.time()
    if s.get("open"):
        return 1.0 - ease((now - s.get("open_t", 0) - DIVE_A) / (DIVE_B - DIVE_A)) if s.get("portal") else 1.0
    if not s.get("portal"):
        return 1.0
    return ease((now - s.get("shut_t", 0) - OUT_A) / (OUT_B - OUT_A))
