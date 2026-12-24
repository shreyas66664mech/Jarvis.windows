"""STUDY MODE: JARVIS becomes a teacher on a black board.

Used by jarvis_desktop_test.py. make_lesson() asks Gemini for a lesson as JSON:
  {"title", "lang", "steps": [{"say", "board", "svg", "scene"}], "answer"}
The dashboard draws it step by step (maths with KaTeX, diagrams as SVG,
3D models with three.js) while JARVIS speaks each step.
"""
import json
import re

from google.genai import types

STUDY_MODELS = ["gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.1-flash-lite"]  # 3.5-lite: ~3 s, correct

LESSON_PROMPT = r"""You are J.A.R.V.I.S. in STUDY MODE: a brilliant, friendly teacher for a student
(physics, mathematics, chemistry, biology, any subject). You teach on a black chalkboard while
speaking out loud, like a great teacher in class: start from the idea, build intuition, then solve
step by step, then give the final answer and one quick tip.

The student may speak English, Kannada, or Kannada mixed with English. Board text is always
English (formulas are universal). "say" is spoken aloud: use natural spoken English, or Kannada
script if the student asked in Kannada (then set "lang" to "kn-IN", else "en-IN").

Return ONLY one JSON object:
{
 "title": "short topic title",
 "lang": "en-IN or kn-IN",
 "steps": [
   {
    "say": "1-3 short spoken sentences for this step (no LaTeX, say formulas in words)",
    "board": "what the teacher writes for this step: short HTML (<b>, <i>, <ul><li>, <br>) with maths in LaTeX: inline $...$, display $$...$$",
    "svg": "OPTIONAL: a clean 2D diagram as inline <svg viewBox=...> (white/yellow/cyan strokes on transparent background, labelled, no scripts), or empty string",
    "scene": "OPTIONAL 3D model object (see below) when 3D really helps (orbits, vectors, molecules, solids, fields, projectile paths), or null"
   }
 ],
 "answer": "final answer in one line (may contain $LaTeX$)",
 "summary": ["3 to 5 short key points to remember from this lesson (may contain $LaTeX$)"],
 "summary_say": "a spoken 1-2 sentence recap of the lesson (no LaTeX)"
}

3D scene format (y is up, keep coordinates within about -5..5):
{"camera":[x,y,z],
 "objects":[
   {"type":"sphere","pos":[x,y,z],"r":0.5,"color":"#ffcc00","label":"Sun"},
   {"type":"box","pos":[x,y,z],"size":[w,h,d],"color":"#4fe3ff","label":""},
   {"type":"cylinder","pos":[x,y,z],"r":0.3,"h":2,"color":"#..."},
   {"type":"cone","pos":[x,y,z],"r":0.4,"h":1,"color":"#..."},
   {"type":"torus","pos":[x,y,z],"r":1,"tube":0.1,"color":"#..."},
   {"type":"plane","pos":[x,y,z],"size":[w,d],"color":"#..."},
   {"type":"arrow","from":[x,y,z],"to":[x,y,z],"color":"#ff4b57","label":"F"},
   {"type":"line","points":[[x,y,z],[x,y,z],...],"color":"#ffffff"},
   {"type":"curve","fn":"y = 0.5*x*x - 2","from":-3,"to":3,"color":"#4fe3ff"}
 ],
 "motion":[
   {"target":0,"kind":"orbit","center":[0,0,0],"radius":3,"speed":1},
   {"target":1,"kind":"spin","speed":1},
   {"target":2,"kind":"oscillate","axis":"y","amplitude":1,"speed":2},
   {"target":3,"kind":"projectile","v":[3,6,0],"g":9.8,"loop":true}
 ]}
"target" is the index in "objects". Only use the types listed. "fn" uses x and JavaScript Math
syntax (Math.sin(x), x*x, Math.sqrt(x)).

Rules: 3 to 7 steps. Be correct; double-check calculations. Keep each "say" short so the
student is not waiting. Use units. Use at most two 3D scenes and only when they add real value.
"""


def make_lesson(client, question, log=print, file=None):  # HAND_MODE_PATCH: file=(mime, bytes)
    """Ask Gemini for a lesson. Returns a dict (always with title/steps/answer)."""
    last = None
    for model in STUDY_MODELS:
        for think in ("low", None):
            try:
                cfg = dict(system_instruction=LESSON_PROMPT, response_mime_type="application/json",
                           temperature=0.4)
                if think:
                    cfg["thinking_config"] = types.ThinkingConfig(thinking_level=think)
                contents = [question]
                if file:
                    contents = [types.Part.from_bytes(data=file[1], mime_type=file[0]),
                                "Teach me what is in this file, as a teacher. If it contains questions "
                                "or problems, solve them step by step."]
                r = client.models.generate_content(model=model, contents=contents,
                                                   config=types.GenerateContentConfig(**cfg))
                return clean_lesson(r.text or "", question)
            except Exception as error:
                last = error
                text = str(error)
                if think and "INVALID_ARGUMENT" in text:
                    continue
                if "429" in text:
                    raise
                break
    raise last


def clean_lesson(raw, question):
    m = re.search(r"\{[\s\S]*\}", raw)
    body = m.group(0) if m else raw
    # LaTeX like \text, \frac, \theta, \nabla written with ONE backslash would be read
    # by JSON as tab / form-feed / newline...; keep them as LaTeX.
    body = re.sub(r'(?<!\\)((?:\\\\)*)\\(?!u[0-9a-fA-F]{4})(?=[a-zA-Z]{2,})', r'\1\\\\', body)
    try:
        data = json.loads(body)
    except ValueError:
        data = json.loads(m.group(0) if m else raw)
    steps = []
    for s in data.get("steps") or []:
        if not isinstance(s, dict):
            continue
        scene = s.get("scene")
        steps.append({
            "say": str(s.get("say") or "").strip(),
            "board": str(s.get("board") or ""),
            "svg": str(s.get("svg") or "") if "<svg" in str(s.get("svg") or "") else "",
            "scene": scene if isinstance(scene, dict) and scene.get("objects") else None,
        })
    if not steps:
        steps = [{"say": "Let me explain.", "board": str(data.get("answer") or raw)[:2000], "svg": "", "scene": None}]
    return {
        "title": str(data.get("title") or "Lesson")[:120],
        "lang": "kn-IN" if str(data.get("lang", "")).startswith("kn") else "en-IN",
        "question": str(question)[:500],
        "steps": steps[:8],
        "answer": str(data.get("answer") or ""),
        "summary": [str(x) for x in (data.get("summary") or []) if str(x).strip()][:6],
        "summary_say": str(data.get("summary_say") or "").strip(),
    }


STUDY_WORDS = r" (study|studying|studies|teacher|teaching|class|learning) mode "


def study_command(text):
    """True = study mode on, False = off, None = not a study-mode command."""
    t = " " + re.sub(r"[^a-z ]", " ", str(text or "").casefold()) + " "
    if not re.search(STUDY_WORDS, t):
        return None
    if re.search(r" (off|of|disable|disabled|stop|close|exit|end|deactivate|finish) ", t):
        return False
    return True
