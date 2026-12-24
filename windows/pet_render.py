"""
3D renderer for the JARVIS dragon pet (pure Python + numpy, no browser).

It ray-traces simple shapes (ellipsoids, rings, flat wing skins), so the
pet can be shown in a truly see-through desktop window.
"""

import math
import random

import numpy as np

# ---------------------------------------------------------------- matrices

def T(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def S(x, y, z):
    return np.diag([x, y, z, 1.0])


def RX(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def RY(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def RZ(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def X(*ms):
    r = ms[0]
    for m in ms[1:]:
        r = r @ m
    return r


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n else v


def align_y(d):
    """Rotation turning +Y to point along d."""
    x, y, z = unit(d)
    s, c = math.hypot(x, z), y
    if s < 1e-6:
        return np.eye(4) if c > 0 else S(1, -1, 1)
    kx, ky, kz, t = z / s, 0.0, -x / s, 1 - c
    m = np.eye(4)
    m[0, 0], m[0, 1], m[0, 2] = c + kx * kx * t, kx * ky * t - kz * s, kx * kz * t + ky * s
    m[1, 0], m[1, 1], m[1, 2] = ky * kx * t + kz * s, c + ky * ky * t, ky * kz * t - kx * s
    m[2, 0], m[2, 1], m[2, 2] = kz * kx * t - ky * s, kz * ky * t + kx * s, c + kz * kz * t
    return m


def seg(a, b, r):
    """Ellipsoid stretched between points a and b (a 'bone')."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    return X(T(*((a + b) / 2)), align_y(d), S(r, np.linalg.norm(d) / 2 * 1.12, r))


def spike(base, w, length, depth):
    """Pointy ellipsoid that starts at base and grows along +Y."""
    return X(base, S(w, length / 2, depth), T(0, 1, 0))


def bez2(a, b, c, t):
    u = 1 - t
    return u * u * np.asarray(a) + 2 * u * t * np.asarray(b) + t * t * np.asarray(c)


def bez3(a, b, c, d, t):
    u = 1 - t
    return (u ** 3 * np.asarray(a) + 3 * u * u * t * np.asarray(b)
            + 3 * u * t * t * np.asarray(c) + t ** 3 * np.asarray(d))


# ---------------------------------------------------------------- materials
# (color, emissive, specular, shininess, metal, rim)
RED = ((0.66, 0.035, 0.05), (0, 0, 0), 0.85, 55, 1.0, 0.12)
RED_D = ((0.42, 0.02, 0.035), (0, 0, 0), 0.7, 45, 0.9, 0.12)
BLACK = ((0.035, 0.035, 0.045), (0, 0, 0), 0.9, 80, 0.8, 0.12)
VISOR = ((0.01, 0.012, 0.02), (0, 0, 0), 1.1, 110, 1.2, 0.25)


def cyan(g):
    return ((0, 0, 0), (0.22 * g, 0.82 * g, 1.0 * g), 0.3, 30, 0.0, 0.0)


def white(g):
    return ((0, 0, 0), (g, g, g), 0.0, 1, 0.0, 0.0)


# ---------------------------------------------------------------- fixed shapes
HORN = ([0.38, 0.55, 0.02], [0.82, 1.15, 0.02], [0.5, 1.5, -0.12])
TAIL = ([0, -0.95, -0.32], [0.05, -1.45, -0.95], [0.85, -1.55, -0.75], [1.1, -1.18, -0.25])
W_P, W_E, W_T = np.array([0, 0, 0.]), np.array([0.5, 0.52, 0.]), np.array([1.28, 0.58, 0.])
W_F = [np.array([1.12, 0.0, 0.]), np.array([0.86, -0.36, 0.]), np.array([0.45, -0.46, 0.])]
WING_SKIN = [W_T, [1.04, 0.27], W_F[0], [0.9, -0.08], W_F[1], [0.6, -0.27], W_F[2], [0.18, -0.12], W_P]
WING_TRIS = []
for _i in range(len(WING_SKIN) - 1):
    WING_TRIS.append((W_E[:2], np.asarray(WING_SKIN[_i], float)[:2], np.asarray(WING_SKIN[_i + 1], float)[:2]))


def horn_r(t):
    return 0.17 * (1 - t) + 0.012


def tail_r(t):
    return 0.18 * (1 - t) + 0.045


HORN_PTS = [(bez2(*HORN, t), horn_r(t) * 1.25) for t in np.linspace(0, 1, 8)]
STRIPE_PTS = []
for _t in np.linspace(0, 1, 6):
    _tt = 0.12 + _t * 0.7
    _q = bez2(*HORN, _tt)
    STRIPE_PTS.append((_q + np.array([0, 0, horn_r(_tt) * 0.98]), 0.028 * (1 - _t * 0.6)))
TAIL_PTS = [(bez3(*TAIL, t), tail_r(t)) for t in np.linspace(0, 1, 10)]
TAIL_SPIKES = [(bez3(*TAIL, t) + np.array([0, tail_r(t) * 0.85, 0]), 0.05 + 0.06 * (1 - t))
               for t in np.arange(0.12, 0.9, 0.11)]
TAIL_END = bez3(*TAIL, 1.0)
TAIL_DIR = unit(TAIL_END - bez3(*TAIL, 0.96))

# 5x5 bitmap for the sleeping "Z"
Z_BITMAP = np.array([[1, 1, 1, 1, 1],
                     [0, 0, 0, 1, 0],
                     [0, 0, 1, 0, 0],
                     [0, 1, 0, 0, 0],
                     [1, 1, 1, 1, 1]], bool)

MOODS = {
    "sleep":   dict(eyeOpen=0.1, glow=0.35, bobAmp=0.025, bobSpeed=1.2, fold=0.85, flapAmp=0.03, flapSpeed=1.5,
                    headPitch=0.28, headTilt=0.12, bodyY=-0.12, armSwing=0.02, tailSwing=0.06),
    "idle":    dict(eyeOpen=1.0, glow=0.8, bobAmp=0.035, bobSpeed=1.6, fold=0.3, flapAmp=0.08, flapSpeed=2.0,
                    headPitch=0.0, headTilt=0.0, bodyY=-0.04, armSwing=0.05, tailSwing=0.18),
    "flying":  dict(eyeOpen=1.05, glow=0.95, bobAmp=0.06, bobSpeed=4.0, fold=0.0, flapAmp=0.55, flapSpeed=10,
                    headPitch=-0.05, headTilt=0.0, bodyY=0.04, armSwing=0.15, tailSwing=0.45),
    "awake":   dict(eyeOpen=1.1, glow=1.0, bobAmp=0.08, bobSpeed=2.6, fold=0.0, flapAmp=0.38, flapSpeed=7,
                    headPitch=-0.05, headTilt=0.0, bodyY=0.05, armSwing=0.12, tailSwing=0.3),
    "working": dict(eyeOpen=1.1, glow=1.0, bobAmp=0.1, bobSpeed=3.2, fold=0.0, flapAmp=0.5, flapSpeed=11,
                    headPitch=-0.05, headTilt=0.0, bodyY=0.08, armSwing=0.18, tailSwing=0.4),
}
MOODS["launching"] = MOODS["idle"]

KEY_RGB = (1, 2, 3)   # see-through color of the window


class PetRenderer:

    def __init__(self, width, height, supersample=2):
        self.w, self.h, self.ss = width, height, supersample
        self.W, self.H = width * supersample, height * supersample
        self.view_h = 4.45                       # world units shown top-to-bottom
        self.y_center = 0.25
        self.scale = self.H / self.view_h        # pixels per world unit
        self.xg = (np.arange(self.W) + 0.5 - self.W / 2) / self.scale
        self.yg = self.y_center + (self.H / 2 - (np.arange(self.H) + 0.5)) / self.scale
        self.view = RX(0.14)

        self.st = dict(MOODS["idle"], time=0.0, yaw=0.0, headYaw=0.0, lean=0.0, bank=0.0,
                       lookPitch=0.0, working=False)
        self.next_blink = 2.0
        self.blink_t = -1.0

    # ------------------------------------------------------------ animation
    def update(self, dt, mood, move):
        st = self.st
        st["time"] += dt
        target = MOODS.get(mood, MOODS["idle"])
        k = 1 - math.exp(-dt * 4)
        for key, val in target.items():
            st[key] += (val - st[key]) * k
        st["working"] = mood == "working"

        flying = mood == "flying"
        k5 = 1 - math.exp(-dt * 5)
        vx = move.get("vx", 0) or 1
        side = 1 if vx > 0 else -1
        if flying:
            yaw_goal = 1.0 * side
        elif mood == "sleep":
            yaw_goal = -0.2
        else:
            yaw_goal = move.get("lx", 0) * 0.35 + math.sin(st["time"] * 0.3) * 0.06
        st["yaw"] += (yaw_goal - st["yaw"]) * k5
        still = flying or mood == "sleep"
        st["headYaw"] += ((0 if still else move.get("lx", 0) * 0.45) - st["headYaw"]) * k5
        st["lookPitch"] += ((0 if still else move.get("ly", 0) * 0.3) - st["lookPitch"]) * k5
        st["lean"] += ((0.22 if flying else 0) - st["lean"]) * k5
        st["bank"] += ((-0.12 * side if flying else 0) - st["bank"]) * k5

        # blink
        self.eye = st["eyeOpen"]
        if mood != "sleep":
            if self.blink_t < 0 and st["time"] > self.next_blink:
                self.blink_t = 0.0
            if self.blink_t >= 0:
                self.blink_t += dt
                self.eye *= max(0.08, abs(math.cos(min(1, self.blink_t / 0.18) * math.pi)))
                if self.blink_t > 0.18:
                    self.blink_t = -1.0
                    self.next_blink = st["time"] + 2.5 + random.random() * 3
        if mood == "launching":
            self.eye *= 0.6 + 0.4 * abs(math.sin(st["time"] * 8))
        self.mood = mood

    # ------------------------------------------------------------ scene
    def build(self):
        st, t = self.st, self.st["time"]
        prims, mats = [], []

        def mat(m):
            mats.append(m)
            return len(mats) - 1

        red, red_d, black, visor = mat(RED), mat(RED_D), mat(BLACK), mat(VISOR)
        V = self.view

        def sph(M, mi):
            prims.append(("s", V @ M, mi, None))

        def ring(M, mi, r0, r1):
            prims.append(("r", V @ M, mi, (r0, r1)))

        def poly(M, mi, tris):
            prims.append(("p", V @ M, mi, tris))

        glow = st["glow"]
        root = X(T(0, st["bodyY"] + math.sin(t * st["bobSpeed"]) * st["bobAmp"], 0), RY(st["yaw"]),
                 RX(st["lean"]), RZ(math.sin(t * 0.9) * 0.025 + st["bank"]))

        # body
        sph(X(root, T(0, -0.62, 0), S(0.58, 0.62, 0.5)), red)
        sph(X(root, T(0, -0.78, 0.18), S(0.44, 0.4, 0.36)), red_d)
        sph(X(root, T(0, -0.08, 0), S(0.3, 0.14, 0.3)), black)
        chest = X(root, T(0, -0.42, 0.47), RX(-0.28))
        pulse = glow * ((0.75 + 0.25 * math.sin(t * 9)) if st["working"] else 1)
        ring(X(chest, S(0.16, 0.16, 0.16)), mat(cyan(pulse)), 0.87, 1.13)
        sph(X(chest, S(0.14, 0.14, 0.03)), black)
        ring(X(chest, T(0, 0, 0.02), S(0.085, 0.085, 0.085)), mat(cyan(pulse * 0.9)), 0.92, 1.08)
        sph(X(chest, T(0, 0, 0.025), S(0.04, 0.04, 0.015)), mat(cyan(pulse * 1.2)))

        limb_glow = mat(cyan(glow * 0.85))
        for sx in (1, -1):
            side = X(root, S(sx, 1, 1))
            arm = X(side, T(0.56, -0.32, 0.03), RZ(0.12 + math.sin(t * 1.3 + sx) * st["armSwing"]), RX(-0.15))
            sph(X(arm, S(0.17, 0.17, 0.17)), red)
            ring(X(arm, T(0.13, 0, 0), RY(math.pi / 2), S(0.1, 0.1, 0.1)), limb_glow, 0.87, 1.13)
            sph(X(arm, T(0.06, -0.28, 0.04), S(0.12, 0.2, 0.13)), red)
            sph(X(arm, T(0.07, -0.5, 0.07), S(0.09, 0.08, 0.09)), black)
            for cx in (-0.05, 0, 0.05):
                sph(spike(X(arm, T(0.07 + cx, -0.55, 0.11), RX(math.pi * 0.9)), 0.022, 0.08, 0.022), black)
            leg = X(side, T(0.28, -1.08, 0.03))
            sph(X(leg, S(0.2, 0.25, 0.21)), red)
            ring(X(leg, T(0.19, 0.08, 0), RY(math.pi / 2), S(0.11, 0.11, 0.11)), limb_glow, 0.87, 1.13)
            sph(X(leg, T(0, -0.27, 0.08), S(0.16, 0.1, 0.24)), red_d)
            for cx in (-0.07, 0, 0.07):
                sph(spike(X(leg, T(cx, -0.3, 0.3), RX(math.pi / 2)), 0.03, 0.08, 0.03), black)

        # tail
        tail = X(root, T(0, -0.95, -0.32), RY(math.sin(t * 1.1) * st["tailSwing"]),
                 RX(math.sin(t * 0.8) * 0.05), T(0, 0.95, 0.32))
        for i, (p, r) in enumerate(TAIL_PTS):
            sph(X(tail, T(*p), S(r, r, r)), red)
            if i:
                q, rq = TAIL_PTS[i - 1]
                sph(X(tail, seg(q, p, (r + rq) / 2)), red)
        for p, s in TAIL_SPIKES:
            sph(spike(X(tail, T(*p)), s * 0.6, s * 1.6, s * 0.6), black)

        # wings
        skin = mat(cyan(0.5 * glow + 0.3))
        for sx in (1, -1):
            flap = math.sin(t * st["flapSpeed"] + (0 if sx > 0 else 0.15)) * st["flapAmp"]
            wing = X(root, S(sx, 1, 1), T(0.34, -0.18, -0.36), RY(0.32 + st["fold"] * 1.0),
                     RZ(0.3 + flap), RX(-0.1), S(1.1, 1.1, 1.1))
            sph(X(wing, seg(W_P, W_E, 0.06)), red)
            sph(X(wing, seg(W_E, W_T, 0.035)), red)
            for F in W_F:
                sph(X(wing, seg(W_E, F, 0.022)), black)
            sph(X(wing, S(0.1, 0.1, 0.1)), black)
            sph(X(wing, T(*W_E), S(0.08, 0.08, 0.08)), red)
            poly(X(wing, T(0, 0, -0.005)), skin, WING_TRIS)

        # tail flame
        flame_base = X(tail, T(*TAIL_END), align_y(TAIL_DIR))
        flame = mat(cyan(glow * 0.9 + 0.25))
        for ax, az, sc in ((0, 0, 1), (0.5, 0.2, 0.75), (-0.5, -0.2, 0.75)):
            flick = 1 + math.sin(t * 12 + ax * 5) * 0.12
            sph(spike(X(flame_base, RX(az), RZ(ax)), 0.07 * sc, 0.3 * sc * flick, 0.07 * sc), flame)

        # head
        head = X(root, T(0, 0.55, 0), RY(st["headYaw"]), RX(st["headPitch"] + st["lookPitch"]), RZ(st["headTilt"]))
        sph(X(head, S(0.85, 0.82, 0.82)), red)
        sph(X(head, T(0, -0.06, 0.5), S(0.66, 0.5, 0.42)), visor)
        stripe = mat(cyan(glow * 0.95))
        pod_ring = mat(cyan(glow * 0.8))
        eye_ring, eye_main, eye_in = mat(cyan(glow * 0.55)), mat(cyan(glow * 1.05)), mat(cyan(glow * 0.6))
        shine = mat(white(0.9 * glow + 0.1))
        op = self.eye
        for sx in (1, -1):
            hs = X(head, S(sx, 1, 1))
            for i in range(1, len(HORN_PTS)):
                (a, ra), (b, rb) = HORN_PTS[i - 1], HORN_PTS[i]
                sph(X(hs, seg(a, b, (ra + rb) / 2)), black)
            sph(X(hs, T(*HORN_PTS[0][0]), S(0.17, 0.17, 0.17)), black)
            for i in range(1, len(STRIPE_PTS)):
                (a, ra), (b, rb) = STRIPE_PTS[i - 1], STRIPE_PTS[i]
                sph(X(hs, seg(a, b, (ra + rb) / 2)), stripe)
            sph(X(hs, T(0.82, -0.04, 0.02), S(0.06, 0.21, 0.21)), red_d)
            ring(X(hs, T(0.88, -0.04, 0.02), RY(math.pi / 2), S(0.15, 0.15, 0.15)), pod_ring, 0.87, 1.13)
            sph(spike(X(hs, T(0.78, 0.2, -0.08), RZ(-1.05), RX(-0.2)), 0.11, 0.36, 0.05), red)
            eye = X(hs, T(0.25, -0.04, 0.885), RY(0.33))
            ring(X(eye, S(0.19, 0.21 * max(op, 0.25), 0.19)), eye_ring, 0.92, 1.08)
            sph(X(eye, S(0.15, 0.18 * op + 1e-3, 0.05)), eye_main)
            sph(X(eye, T(0, 0, 0.02), S(0.085, 0.1 * op + 1e-3, 0.045)), eye_in)
            sph(X(eye, T(-0.05 * sx, 0.065 * op, 0.045), S(0.04, 0.04 * op + 1e-3, 0.02)), shine)
        return prims, mats

    # ------------------------------------------------------------ ray tracing
    def _rect(self, c, r):
        sc = self.scale
        x0 = int((c[0] - r) * sc + self.W / 2)
        x1 = int((c[0] + r) * sc + self.W / 2) + 2
        y0 = int(self.H / 2 - (c[1] + r - self.y_center) * sc)
        y1 = int(self.H / 2 - (c[1] - r - self.y_center) * sc) + 2
        return max(0, x0), min(self.W, x1), max(0, y0), min(self.H, y1)

    def render(self):
        """Returns (rgb uint8 [h,w,3] with KEY_RGB as background)."""
        prims, mats = self.build()
        W, H = self.W, self.H
        tb = np.full((H, W), np.inf)
        nb = np.zeros((H, W, 3))
        mb = np.zeros((H, W), np.int32)
        Z0 = 20.0

        for kind, M, mi, extra in prims:
            A = M[:3, :3]
            c = M[:3, 3]
            if kind == "p":
                pts = []
                for tri in extra:
                    for v in tri:
                        pts.append(A @ np.array([v[0], v[1], 0.0]) + c)
                pts = np.array(pts)
                lo, hi = pts.min(0), pts.max(0)
                cc, rr = (lo + hi) / 2, max(hi[0] - lo[0], hi[1] - lo[1]) / 2 + 0.02
            else:
                rr = np.linalg.norm(A, axis=0).max() * (extra[1] if kind == "r" else 1.0)
                cc = c
            x0, x1, y0, y1 = self._rect(cc, rr)
            if x0 >= x1 or y0 >= y1:
                continue
            try:
                Mi = np.linalg.inv(M)
            except np.linalg.LinAlgError:
                continue
            xs = self.xg[x0:x1][None, :]
            ys = self.yg[y0:y1][:, None]
            Ox = Mi[0, 0] * xs + Mi[0, 1] * ys + (Mi[0, 2] * Z0 + Mi[0, 3])
            Oy = Mi[1, 0] * xs + Mi[1, 1] * ys + (Mi[1, 2] * Z0 + Mi[1, 3])
            Oz = Mi[2, 0] * xs + Mi[2, 1] * ys + (Mi[2, 2] * Z0 + Mi[2, 3])
            D = -Mi[:3, 2]

            if kind == "s":
                a = D @ D
                b = 2 * (Ox * D[0] + Oy * D[1] + Oz * D[2])
                cq = Ox * Ox + Oy * Oy + Oz * Oz - 1
                disc = b * b - 4 * a * cq
                hit = disc > 0
                if not hit.any():
                    continue
                tt = (-b - np.sqrt(np.maximum(disc, 0))) / (2 * a)
                nx, ny, nz = Ox + tt * D[0], Oy + tt * D[1], Oz + tt * D[2]
                N = (Mi[0, :3][:, None, None] * nx + Mi[1, :3][:, None, None] * ny
                     + Mi[2, :3][:, None, None] * nz)
            else:
                if abs(D[2]) < 1e-9:
                    continue
                tt = -Oz / D[2]
                Px, Py = Ox + tt * D[0], Oy + tt * D[1]
                if kind == "r":
                    r2 = Px * Px + Py * Py
                    hit = (r2 >= extra[0] ** 2) & (r2 <= extra[1] ** 2)
                else:
                    hit = np.zeros(Px.shape, bool)
                    for a2, b2, c2 in extra:
                        e0 = (b2[0] - a2[0]) * (Py - a2[1]) - (b2[1] - a2[1]) * (Px - a2[0])
                        e1 = (c2[0] - b2[0]) * (Py - b2[1]) - (c2[1] - b2[1]) * (Px - b2[0])
                        e2 = (a2[0] - c2[0]) * (Py - c2[1]) - (a2[1] - c2[1]) * (Px - c2[0])
                        hit |= ((e0 >= 0) & (e1 >= 0) & (e2 >= 0)) | ((e0 <= 0) & (e1 <= 0) & (e2 <= 0))
                if not hit.any():
                    continue
                n = Mi[2, :3]
                N = np.broadcast_to(n[:, None, None], (3,) + Px.shape)

            sub_t = tb[y0:y1, x0:x1]
            upd = hit & (tt < sub_t)
            if not upd.any():
                continue
            sub_t[upd] = tt[upd]
            sub_n = nb[y0:y1, x0:x1]
            for k in range(3):
                sub_n[..., k][upd] = N[k][upd]
            mb[y0:y1, x0:x1][upd] = mi

        mask = np.isfinite(tb)
        rgb = np.zeros((H, W, 3))
        if mask.any():
            rgb[mask] = self._shade(nb[mask], mb[mask], mats)
        return self._finish(rgb, mask)

    def _shade(self, N, mi, mats):
        col = np.array([m[0] for m in mats], float)[mi]
        emi = np.array([m[1] for m in mats], float)[mi]
        spec = np.array([m[2] for m in mats], float)[mi][:, None]
        shin = np.array([m[3] for m in mats], float)[mi]
        metal = np.array([m[4] for m in mats], float)[mi][:, None]
        rim = np.array([m[5] for m in mats], float)[mi][:, None]

        N = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)
        N[N[:, 2] < 0] *= -1                       # double-sided
        V = np.array([0, 0, 1.0])
        L1, L2 = unit([-0.5, 0.8, 0.7]), unit([0.8, 0.1, 0.4])
        H1, H2 = unit(L1 + V), unit(L2 + V)
        d1 = np.maximum(N @ L1, 0)[:, None]
        d2 = (np.maximum(N @ L2, 0) * 0.35)[:, None]
        s = (np.power(np.maximum(N @ H1, 0), shin)
             + 0.45 * np.power(np.maximum(N @ H2, 0), shin * 0.6))[:, None]
        nv = np.clip(N[:, 2], 0, 1)[:, None]
        fr = (1 - nv) ** 3
        ry = (2 * N[:, 2:3] * N[:, 1:2])           # reflected ray, y part
        e = np.clip((ry + 0.1) / 1.0, 0, 1)
        e = e * e * (3 - 2 * e)
        env = np.array([0.04, 0.05, 0.08]) * (1 - e) + np.array([0.95, 0.97, 1.0]) * e
        c = (col * (0.2 + d1 * 0.85 + d2) + spec * s + metal * env * col * 0.45
             + fr * spec * 0.35 * env + emi + np.array([0, 0.75, 1.0]) * (1 - nv) ** 4 * rim)
        return np.clip(c, 0, 1)

    def _finish(self, rgb, mask):
        ss, h, w = self.ss, self.h, self.w
        if ss > 1:
            m4 = mask.reshape(h, ss, w, ss)
            cov = m4.sum(axis=(1, 3))
            tot = (rgb * mask[..., None]).reshape(h, ss, w, ss, 3).sum(axis=(1, 3))
            solid = cov >= (ss * ss) / 2
            out = tot / np.maximum(cov, 1)[..., None]
        else:
            solid, out = mask, rgb
        img = np.empty((h, w, 3), np.uint8)
        img[:] = KEY_RGB
        px = (out[solid] * 255 + 0.5).astype(np.uint8)
        # never paint the exact see-through color by accident
        same = (px[:, 0] == KEY_RGB[0]) & (px[:, 1] == KEY_RGB[1]) & (px[:, 2] == KEY_RGB[2])
        px[same] = (KEY_RGB[0] + 1, KEY_RGB[1] + 1, KEY_RGB[2] + 1)
        img[solid] = px
        if getattr(self, "mood", "") == "sleep":
            self._draw_z(img)
        return img

    def _draw_z(self, img):
        h, w = img.shape[:2]
        t = self.st["time"]
        for i, size in enumerate((2, 1, 1)):
            q = (t / 3 + i / 3) % 1
            if math.sin(q * math.pi) < 0.35:
                continue
            k = max(1, int(round(size * h / 110)))
            x = int(w * 0.66 + q * w * 0.15)
            y = int(h * 0.3 - q * h * 0.22)
            big = np.kron(Z_BITMAP, np.ones((k, k), bool))
            ys, xs = np.nonzero(big)
            ys, xs = ys + y, xs + x
            ok = (ys >= 0) & (ys < h) & (xs >= 0) & (xs < w)
            img[ys[ok], xs[ok]] = (143, 240, 255)
