"""JARVIS LONG-TERM MEMORY: one SQLite file on the pen drive (jarvis_memory.db).
Full-text search (FTS5) finds relevant memories offline; they are given to Gemini (RAG)."""
import datetime
import json
import os
import re
import sqlite3
import subprocess
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB = BASE / "jarvis_memory.db"
_LOCK = threading.Lock()
NO_WINDOW = 0x08000000

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, ts REAL, heard TEXT, action TEXT, target TEXT,
    message TEXT, reply TEXT, guest INTEGER DEFAULT 0, pc TEXT);
CREATE TABLE IF NOT EXISTS memories(id INTEGER PRIMARY KEY, ts REAL, kind TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, name TEXT, last_used REAL, pc TEXT);
CREATE TABLE IF NOT EXISTS deadlines(id INTEGER PRIMARY KEY, title TEXT, due REAL, done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS routines(id INTEGER PRIMARY KEY, workflow TEXT, at TEXT, days TEXT DEFAULT 'daily',
    last_run TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS stats(ts REAL, cpu REAL, ram REAL, battery REAL, plugged INTEGER, disk_free_gb REAL);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(text, kind, ref UNINDEXED, ts UNINDEXED);
"""


def _db():
    c = sqlite3.connect(str(DB), timeout=10)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _LOCK, _db() as c:
        c.executescript(SCHEMA)
        # bring in the old notes.json once
        if not get("notes_migrated"):
            try:
                for n in json.loads((BASE / "notes.json").read_text(encoding="utf-8")):
                    _add_memory(c, "note", n.get("text", ""))
            except Exception:
                pass
            c.execute("INSERT OR REPLACE INTO kv VALUES('notes_migrated','1')")


def get(k, default=None):
    try:
        with _db() as c:
            r = c.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
            return r["v"] if r else default
    except Exception:
        return default


def put(k, v):
    with _LOCK, _db() as c:
        c.execute("INSERT OR REPLACE INTO kv VALUES(?,?)", (k, str(v)))


def _pc():
    return (os.environ.get("COMPUTERNAME") or "PC").upper()


def _add_memory(c, kind, text):
    text = str(text or "").strip()
    if not text:
        return
    now = time.time()
    cur = c.execute("INSERT INTO memories(ts,kind,text) VALUES(?,?,?)", (now, kind, text))
    c.execute("INSERT INTO search(text,kind,ref,ts) VALUES(?,?,?,?)", (text, kind, f"m{cur.lastrowid}", now))


# ---------------- writing ----------------
def log_event(heard, action, target, message, reply, guest=False):
    heard = str(heard or "").strip()
    if not heard or action in ("ignore", ""):
        return
    now = time.time()
    with _LOCK, _db() as c:
        cur = c.execute("INSERT INTO events(ts,heard,action,target,message,reply,guest,pc) VALUES(?,?,?,?,?,?,?,?)",
                        (now, heard, action, str(target or ""), str(message or ""), str(reply or ""), int(guest), _pc()))
        if not guest:
            txt = f"{heard} -> {action} {target}".strip() + (f" ({reply})" if reply else "")
            c.execute("INSERT INTO search(text,kind,ref,ts) VALUES(?,?,?,?)", (txt, "event", f"e{cur.lastrowid}", now))


def add_memory(kind, text):
    with _LOCK, _db() as c:
        _add_memory(c, kind, text)


def forget_all_notes():
    with _LOCK, _db() as c:
        c.execute("DELETE FROM memories WHERE kind='note'")
        c.execute("DELETE FROM search WHERE kind='note'")


def add_file(path, used=None):
    p = str(path)
    with _LOCK, _db() as c:
        c.execute("INSERT OR REPLACE INTO files VALUES(?,?,?,?)", (p, Path(p).name, used or time.time(), _pc()))
        c.execute("DELETE FROM search WHERE ref=?", (f"f{p}",))
        c.execute("INSERT INTO search(text,kind,ref,ts) VALUES(?,?,?,?)",
                  (f"file {Path(p).name} in folder {Path(p).parent}", "file", f"f{p}", used or time.time()))


def _lnk_target(path):
    """Read the target path out of a Windows .lnk shortcut (no PowerShell needed)."""
    import struct
    b = Path(path).read_bytes()
    if len(b) < 0x4C or b[:4] != b"\x4c\x00\x00\x00":
        return ""
    flags = struct.unpack_from("<I", b, 0x14)[0]
    pos = 0x4C
    if flags & 0x1:                                   # LinkTargetIDList
        pos += 2 + struct.unpack_from("<H", b, pos)[0]
    if not flags & 0x2:                               # no LinkInfo
        return ""
    li = pos
    hsize, liflags = struct.unpack_from("<II", b, li + 4)
    if not liflags & 0x1:
        return ""
    base_off, _, suffix_off = struct.unpack_from("<III", b, li + 16)

    def cstr(off, wide):
        if wide:
            end = off
            while end + 1 < len(b) and b[end:end + 2] != b"\x00\x00":
                end += 2
            return b[off:end].decode("utf-16-le", "ignore")
        end = b.index(b"\x00", off)
        return b[off:end].decode("mbcs", "ignore")
    if hsize >= 0x24:
        ubase, usuf = struct.unpack_from("<II", b, li + 28)
        base, suf = cstr(li + ubase, True), cstr(li + usuf, True) if usuf else ""
    else:
        base, suf = cstr(li + base_off, False), cstr(li + suffix_off, False)
    return base + suf


def index_recent_files(limit=200):
    """Learn the files you used lately on this PC (Windows 'Recent' list)."""
    recent = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Recent"
    if not recent.is_dir():
        return 0
    n = 0
    for link in sorted(recent.glob("*.lnk"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]:
        try:
            target = _lnk_target(link)
        except Exception:
            continue
        if target and Path(target).suffix and ":" in target:
            add_file(target, link.stat().st_mtime)
            n += 1
    return n


# ---------------- deadlines & routines ----------------
def add_deadline(title, due):
    with _LOCK, _db() as c:
        c.execute("INSERT INTO deadlines(title,due) VALUES(?,?)", (title, due))
        _add_memory(c, "deadline", f"Deadline: {title} on {datetime.datetime.fromtimestamp(due):%A %d %B %Y %I:%M %p}")


def upcoming_deadlines(days=7):
    now = time.time()
    with _db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM deadlines WHERE done=0 AND due>? AND due<? ORDER BY due",
                                           (now - 3600, now + days * 86400))]


def add_routine(workflow, at, days="daily"):
    with _LOCK, _db() as c:
        c.execute("INSERT INTO routines(workflow,at,days) VALUES(?,?,?)", (workflow, at, days))


def routines():
    with _db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM routines ORDER BY at")]


def delete_routines(workflow=None):
    with _LOCK, _db() as c:
        if workflow:
            c.execute("DELETE FROM routines WHERE lower(workflow)=lower(?)", (workflow,))
        else:
            c.execute("DELETE FROM routines")


def mark_routine(rid, day):
    with _LOCK, _db() as c:
        c.execute("UPDATE routines SET last_run=? WHERE id=?", (day, rid))


# ---------------- performance ----------------
def add_stat(cpu, ram, battery, plugged, disk):
    with _LOCK, _db() as c:
        c.execute("INSERT INTO stats VALUES(?,?,?,?,?,?)", (time.time(), cpu, ram, battery, int(plugged), disk))
        c.execute("DELETE FROM stats WHERE ts<?", (time.time() - 14 * 86400,))


def stat_summary(hours=24):
    with _db() as c:
        r = c.execute("SELECT avg(cpu) a, max(cpu) mx, avg(ram) r, count(*) n FROM stats WHERE ts>?",
                      (time.time() - hours * 3600,)).fetchone()
        return dict(r) if r and r["n"] else None


# ---------------- reading (RAG) ----------------
STOP = set("a an the is are was were i you me my your to of in on at for and or what where when how do did does "
           "it this that with about please jarvis hey tell show can could would". split())


def search(query, limit=6):
    words = [w for w in re.findall(r"[a-z0-9]+", str(query or "").lower()) if w not in STOP and len(w) > 1]
    if not words:
        return []
    q = " OR ".join(f'"{w}"*' for w in words[:10])
    try:
        with _db() as c:
            rows = c.execute("SELECT text, kind, ts, bm25(search) s FROM search WHERE search MATCH ? "
                             "ORDER BY s LIMIT 40", (q,)).fetchall()
    except Exception:
        return []
    now = time.time()
    # mix relevance with recency, notes/deadlines first
    scored = sorted(rows, key=lambda r: r["s"] - (2 if r["kind"] in ("note", "deadline") else 0)
                    - 1.5 / (1 + (now - float(r["ts"])) / 86400))
    out, seen = [], set()
    for r in scored:
        if r["text"] in seen:
            continue
        seen.add(r["text"])
        out.append(f"[{r['kind']}, {datetime.datetime.fromtimestamp(float(r['ts'])):%d %b %I:%M %p}] {r['text']}")
        if len(out) >= limit:
            break
    return out


def last_activity(n=5):
    with _db() as c:
        rows = c.execute("SELECT ts, heard, action, target FROM events WHERE guest=0 AND action NOT IN "
                         "('answer','ignore','help') ORDER BY ts DESC LIMIT ?", (n,)).fetchall()
    return [dict(r) for r in rows]


def recent_files(n=8):
    with _db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM files ORDER BY last_used DESC LIMIT ?", (n,))]


def counts():
    with _db() as c:
        return {t: c.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                for t in ("events", "memories", "files", "deadlines", "routines", "stats")}
