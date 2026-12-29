"""the red eye of Number Three: always on top while the laptop is guarded, so everybody can see that the camera is on.
It reads words from the main program (watch, ask, alarm, close) and ends with it."""
import math, sys, threading, time, tkinter as tk
S = {"mode": "start", "t": time.time()}


def read():
    for l in sys.stdin:
        S.update(mode=l.strip(), t=time.time())
    S["mode"] = "close"


try:
    import ctypes; ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
r = tk.Tk(); r.overrideredirect(True); r.attributes("-topmost", True); r.configure(bg="#050505")
SW, SH = r.winfo_screenwidth(), r.winfo_screenheight()
c = tk.Canvas(r, bg="#050505", highlightthickness=0); c.pack(fill="both", expand=True)
TEXT = {"start": ("NUMBER THREE IS WAKING UP", "20 seconds to go"), "watch": ("NUMBER THREE IS GUARDING", "camera is on"),
        "ask": ("WHO IS THERE?", "Owner, say:  Hey Jarvis, I am back"), "alarm": ("THIS LAPTOP IS GUARDED", "The owner is being called")}
now = [None]


def place(big):
    if now[0] != big:
        now[0] = big
        r.geometry(f"{SW}x{SH}+0+0" if big else f"{int(SH * .62)}x{int(SH * .1)}+{int(SH * .02)}+{int(SH * .02)}")


def eye(x, y, s, t, hot):
    look = s * .22 * math.sin(t * 1.3)
    p = 1 + .08 * math.sin(t * (9 if hot else 3))
    for k, col in ((1.25, "#1a0000"), (1.1, "#3a0000"), (1, "#7a0000")):
        c.create_oval(x - s * k * p, y - s * .62 * k * p, x + s * k * p, y + s * .62 * k * p, fill=col, outline="")
    for k, col in ((.5, "#ff2020"), (.36, "#ff6a3a"), (.2, "#120000"), (.07, "#ffffff")):
        c.create_oval(x + look - s * k, y - s * k, x + look + s * k, y + s * k, fill=col, outline="")


def tick():
    m, t = S["mode"], time.time()
    if m == "close":
        r.destroy(); return
    big = m in ("ask", "alarm") and t - S["t"] < 14            # then small again: nobody is locked out
    place(big); c.delete("all")
    a, b = TEXT.get(m, TEXT["watch"])
    if big:
        if m == "alarm" and int(t * 4) % 2:
            c.configure(bg="#2a0000")
        else:
            c.configure(bg="#050505")
        eye(SW / 2, SH * .4, SH * .26, t, True)
        c.create_text(SW / 2, SH * .72, text=a, fill="#ff3030", font=("Bahnschrift", int(SH * .055), "bold"))
        c.create_text(SW / 2, SH * .82, text=b, fill="#ffffff", font=("Bahnschrift", int(SH * .028)))
    else:
        c.configure(bg="#050505"); h = SH * .1
        if m == "start":
            b = f"{max(0, 20 - int(t - S['t']))} seconds to go"
        eye(h * .62, h / 2, h * .38, t, False)
        c.create_text(h * 1.25, h * .35, anchor="w", text=a, fill="#ff4040", font=("Bahnschrift", int(h * .14), "bold"))
        c.create_text(h * 1.25, h * .66, anchor="w", text=b, fill="#dddddd", font=("Bahnschrift", int(h * .11)))
    r.after(40 if big else 90, tick)


threading.Thread(target=read, daemon=True).start()
tick(); r.mainloop()
