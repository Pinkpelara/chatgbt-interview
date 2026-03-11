from __future__ import annotations

import json
import random
import re
import sqlite3
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import os

BASE = Path(__file__).parent
DB_PATH = Path("/tmp/seatvio.db") if os.getenv("VERCEL") else BASE / "seatvio.db"

ARCHETYPES = [
    "The Validator",
    "The Skeptic",
    "The Timekeeper",
    "The Silence Specialist",
    "The Warm Challenger",
    "The Panel Lead",
]

FRAMEWORK_LIBRARY = ["STAR", "SOAR", "CARL", "5-Point Leadership Story", "Negotiation Anchoring + BATNA"]


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    full_name TEXT,
    anxiety_level INTEGER DEFAULT 5,
    years_experience INTEGER DEFAULT 0,
    target_roles TEXT,
    interview_date TEXT,
    plan TEXT DEFAULT 'free',
    notifications_enabled INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    company TEXT NOT NULL,
    role TEXT NOT NULL,
    stage TEXT NOT NULL,
    resume_text TEXT NOT NULL,
    jd_text TEXT NOT NULL,
    match_score INTEGER NOT NULL,
    skills_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    confidence INTEGER DEFAULT 50,
    last_reviewed TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL,
    format TEXT NOT NULL,
    archetype TEXT NOT NULL,
    transcript TEXT NOT NULL,
    debrief_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            conn.execute(
                "INSERT INTO users(email,password,full_name,anxiety_level,years_experience,target_roles,plan) VALUES(?,?,?,?,?,?,?)",
                ("demo@seatvio.app", "demo123", "Demo Candidate", 7, 4, "Product Manager, Program Manager", "pro"),
            )


def parse_skills(text):
    tokens = re.findall(r"[A-Za-z][A-Za-z\+#\.\-]{2,}", text)
    stop = {"with", "that", "from", "this", "your", "have", "team", "years", "experience", "role", "company"}
    out = []
    for t in tokens:
        if t.lower() in stop:
            continue
        tt = t.title()
        if tt not in out:
            out.append(tt)
    return out[:12]


def question_bank(app_row):
    skills = app_row["skills_json"].split(",") if app_row["skills_json"] else []
    role, company = app_row["role"], app_row["company"]
    base = [
        f"Walk me through a {role} project where you drove measurable business impact.",
        f"Why {company}, and why this role now?",
        "Describe a time you handled disagreement with a cross-functional stakeholder.",
        "Tell me about a failure and what changed in your execution afterward.",
        "How do you prioritize under conflicting deadlines and incomplete data?",
    ] + [f"How have you used {s} in a high-pressure situation?" for s in skills[:5]]
    categories = ["Behavioral", "Motivation", "Leadership", "Execution", "Technical"]
    return [{"id": i + 1, "question": q, "category": categories[i % 5]} for i, q in enumerate(base)]


def compute_match(resume_text, jd_text):
    r = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", resume_text)}
    j = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", jd_text)}
    return 0 if not j else max(35, min(98, int((len(r & j) / len(j)) * 100)))


def build_debrief(transcript):
    turns = [t for t in transcript.split("\n") if t.strip()]
    weak = sum(1 for t in turns if "um" in t.lower() or "not sure" in t.lower())
    confidence = max(40, 90 - weak * 8)
    structure = max(35, 85 - weak * 5)
    clarity = max(30, 88 - weak * 6)
    return {
        "scores": {"confidence": confidence, "structure": structure, "clarity": clarity},
        "hiring_probability": round((confidence + structure + clarity) / 3),
        "next_targets": [
            "Use STAR openings in first 15 seconds.",
            "Add one metric in every leadership story.",
            "Pause 1 second before answering tough follow-ups.",
        ],
        "moment_map": [
            {"minute": 2, "tag": "Strong", "note": "Good opener and concise framing."},
            {"minute": 8, "tag": "Risk", "note": "Answer lacked quantification; add metric."},
            {"minute": 14, "tag": "Pressure", "note": "Handled pushback with calm tone."},
        ],
        "coach_audio_script": "You stayed composed. Next session, tighten examples with measurable outcomes.",
    }


def index_html():
    archetypes = "".join([f"<option>{a}</option>" for a in ARCHETYPES])
    frameworks = "".join([f"<li>{f}</li>" for f in FRAMEWORK_LIBRARY])
    tpl = (BASE / "templates/index.html").read_text()
    return tpl.replace("{{ARCHETYPES}}", archetypes).replace("{{FRAMEWORKS}}", frameworks)


class Handler(BaseHTTPRequestHandler):
    def _json(self, payload, code=200):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _text(self, payload, content_type="text/html", code=200):
        body = payload.encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        l = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(l).decode() or "{}")

    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/":
            return self._text(index_html())
        if p == "/static/app.js":
            return self._text((BASE / "static/app.js").read_text(), "application/javascript")
        if p == "/static/styles.css":
            return self._text((BASE / "static/styles.css").read_text(), "text/css")
        if p == "/api/profile":
            with db() as conn:
                row = conn.execute("SELECT * FROM users ORDER BY id LIMIT 1").fetchone()
            return self._json(dict(row))
        if p == "/api/applications":
            with db() as conn:
                rows = conn.execute("SELECT * FROM applications ORDER BY created_at DESC").fetchall()
            return self._json([dict(r) for r in rows])
        if p.startswith("/api/prepare/"):
            aid = int(p.split("/")[-1])
            with db() as conn:
                a = conn.execute("SELECT * FROM applications WHERE id=?", (aid,)).fetchone()
                ans = conn.execute("SELECT * FROM answers WHERE application_id=?", (aid,)).fetchall()
            if not a:
                return self._json({"error": "Application not found"}, 404)
            return self._json({"application": dict(a), "questions": question_bank(a), "answers": [dict(x) for x in ans], "frameworks": FRAMEWORK_LIBRARY})
        if p.startswith("/api/observe/"):
            aid = int(p.split("/")[-1])
            with db() as conn:
                a = conn.execute("SELECT * FROM applications WHERE id=?", (aid,)).fetchone()
            if not a:
                return self._json({"error": "Application not found"}, 404)
            perfect = [
                "Strong opening aligned to role and company mission.",
                "Quantified impact with clear metric and ownership.",
                "Handled skeptical pushback with evidence and composure.",
                "Closed with strategic questions and confident summary.",
            ]
            caution = [
                "Generic motivation answer with no company-specific detail.",
                "Rambling story without structure or measurable result.",
                "Defensive response when challenged on tradeoffs.",
                "Weak close, no thoughtful questions for panel.",
            ]
            return self._json({"perfect": perfect, "cautionary": caution, "split_view": list(zip(perfect, caution))})
        if p == "/api/history":
            with db() as conn:
                rows = conn.execute("SELECT * FROM sessions ORDER BY created_at DESC").fetchall()
            return self._json([dict(r) for r in rows])
        return self._json({"error": "Not found"}, 404)

    def do_POST(self):
        p = urlparse(self.path).path
        payload = self._body()
        if p == "/api/profile":
            with db() as conn:
                conn.execute(
                    "UPDATE users SET full_name=?, anxiety_level=?, years_experience=?, target_roles=?, interview_date=?, plan=?, notifications_enabled=? WHERE id=(SELECT id FROM users ORDER BY id LIMIT 1)",
                    (
                        payload.get("full_name", ""), int(payload.get("anxiety_level", 5)), int(payload.get("years_experience", 0)),
                        payload.get("target_roles", ""), payload.get("interview_date", ""), payload.get("plan", "free"),
                        1 if str(payload.get("notifications_enabled", "")).lower() in {"1", "true", "on"} else 0,
                    ),
                )
            return self._json({"ok": True})
        if p == "/api/applications":
            resume, jd = payload["resume_text"], payload["jd_text"]
            skills = parse_skills(resume + " " + jd)
            match = compute_match(resume, jd)
            with db() as conn:
                conn.execute(
                    "INSERT INTO applications(user_id,company,role,stage,resume_text,jd_text,match_score,skills_json,created_at) VALUES(1,?,?,?,?,?,?,?,?)",
                    (payload["company"], payload["role"], payload.get("stage", "Phone Screen"), resume, jd, match, ",".join(skills), datetime.utcnow().isoformat()),
                )
            return self._json({"ok": True, "match_score": match, "skills": skills})
        if p == "/api/answers":
            with db() as conn:
                conn.execute(
                    "INSERT INTO answers(application_id,question,answer,confidence,last_reviewed) VALUES(?,?,?,?,?)",
                    (int(payload["application_id"]), payload["question"], payload["answer"], int(payload.get("confidence", 50)), datetime.utcnow().isoformat()),
                )
            return self._json({"ok": True})
        if p == "/api/perform":
            debrief = build_debrief(payload["transcript"])
            with db() as conn:
                conn.execute(
                    "INSERT INTO sessions(application_id,format,archetype,transcript,debrief_json,created_at) VALUES(?,?,?,?,?,?)",
                    (int(payload["application_id"]), payload.get("format", "One-on-One"), payload.get("archetype", random.choice(ARCHETYPES)), payload["transcript"], json.dumps(debrief), datetime.utcnow().isoformat()),
                )
                sid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            return self._json({"ok": True, "session_id": sid, "debrief": debrief})
        return self._json({"error": "Not found"}, 404)


def run():
    init_db()
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("Serving Seatvio on http://0.0.0.0:8000")
    server.serve_forever()


if __name__ == "__main__":
    run()
