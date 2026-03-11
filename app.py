from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, make_response, request

BASE = Path(__file__).parent
DB_PATH = Path('/tmp/seatvio.db') if os.getenv('VERCEL') else BASE / 'seatvio.db'
SESSION_TTL_DAYS = 14


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  email_verified INTEGER DEFAULT 0,
  full_name TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_profiles (
  user_id INTEGER PRIMARY KEY,
  current_role TEXT,
  years_experience TEXT,
  current_industry TEXT,
  target_industry TEXT,
  work_arrangement TEXT,
  anxiety_level INTEGER DEFAULT 5,
  interview_difficulty_text TEXT,
  linkedin_url TEXT,
  portfolio_url TEXT,
  onboarding_complete INTEGER DEFAULT 0,
  notifications_json TEXT DEFAULT '{}',
  FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS auth_sessions (
  token TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL,
  expires_at TEXT NOT NULL,
  FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS applications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  company_name TEXT NOT NULL,
  job_title TEXT NOT NULL,
  stage TEXT NOT NULL,
  jd_text TEXT NOT NULL,
  resume_text TEXT NOT NULL,
  alignment_score INTEGER NOT NULL,
  required_skills_json TEXT NOT NULL,
  preferred_skills_json TEXT NOT NULL,
  skill_gaps_json TEXT NOT NULL,
  strengths_json TEXT NOT NULL,
  missing_keywords_json TEXT NOT NULL,
  likely_probes_json TEXT NOT NULL,
  values_language_json TEXT NOT NULL,
  interview_format_prediction TEXT NOT NULL,
  real_interview_date TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY(user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS questions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  application_id INTEGER NOT NULL,
  question_text TEXT NOT NULL,
  question_type TEXT NOT NULL,
  why_asked TEXT NOT NULL,
  framework TEXT NOT NULL,
  model_answer TEXT NOT NULL,
  what_not_to_say TEXT NOT NULL,
  time_guidance_seconds INTEGER NOT NULL,
  likely_followup TEXT NOT NULL,
  difficulty INTEGER NOT NULL,
  FOREIGN KEY(application_id) REFERENCES applications(id)
);

CREATE TABLE IF NOT EXISTS user_answers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  question_id INTEGER NOT NULL,
  answer_text TEXT NOT NULL,
  confidence_rating INTEGER DEFAULT 3,
  status TEXT DEFAULT 'Drafting',
  practice_count INTEGER DEFAULT 1,
  is_favorite INTEGER DEFAULT 0,
  created_at TEXT NOT NULL,
  FOREIGN KEY(user_id) REFERENCES users(id),
  FOREIGN KEY(question_id) REFERENCES questions(id)
);

CREATE TABLE IF NOT EXISTS interview_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,
  application_id INTEGER NOT NULL,
  stage TEXT NOT NULL,
  intensity TEXT NOT NULL,
  duration_minutes INTEGER NOT NULL,
  format TEXT NOT NULL,
  characters_json TEXT NOT NULL,
  transcript TEXT DEFAULT '',
  status TEXT DEFAULT 'Completed',
  analysis_json TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY(user_id) REFERENCES users(id),
  FOREIGN KEY(application_id) REFERENCES applications(id)
);
"""


def hash_password(password: str) -> str:
    # lightweight deterministic hash for demo only
    import hashlib

    return hashlib.sha256(password.encode()).hexdigest()


def init_db() -> None:
    now = datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.executescript(SCHEMA)
        existing = conn.execute("SELECT id FROM users WHERE email='demo@seatvio.app'").fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO users(email,password_hash,email_verified,full_name,created_at) VALUES(?,?,?,?,?)",
                ("demo@seatvio.app", hash_password("demo12345"), 1, "Demo Candidate", now),
            )
            uid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            conn.execute(
                "INSERT INTO user_profiles(user_id,current_role,years_experience,current_industry,target_industry,work_arrangement,anxiety_level,onboarding_complete,notifications_json) VALUES(?,?,?,?,?,?,?,?,?)",
                (uid, "Product Manager", "3-5", "Technology", "Technology", "Hybrid", 7, 1, json.dumps({"weekly": True, "countdown": True})),
            )


def extract_keywords(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    stop = {"with", "that", "from", "this", "have", "were", "your", "their", "about", "role", "team", "will", "must", "required"}
    out: list[str] = []
    for w in words:
        if w in stop:
            continue
        if w not in out:
            out.append(w)
    return out[:50]


def parse_resume_and_jd(resume: str, jd: str) -> dict[str, Any]:
    resume_kw = set(extract_keywords(resume))
    jd_kw = extract_keywords(jd)
    req = jd_kw[:10]
    pref = jd_kw[10:18]
    strengths = [k for k in req if k in resume_kw][:8]
    gaps = [k for k in req if k not in resume_kw][:8]
    missing = [k for k in jd_kw if k not in resume_kw][:12]
    overlap = len(set(jd_kw) & resume_kw)
    alignment = 35 if not jd_kw else max(35, min(97, int((overlap / max(1, len(jd_kw))) * 100)))
    likely_probes = gaps[:5] + ["career transition narrative", "ownership vs team contribution"]
    values = [k for k in jd_kw if k in {"ownership", "collaboration", "impact", "quality", "speed", "leadership", "customer"}]
    prediction = "Mixed" if {"sql", "python", "analysis"} & set(jd_kw) else "Behavioral"
    return {
        "alignment_score": alignment,
        "required_skills": req,
        "preferred_skills": pref,
        "skill_gaps": gaps,
        "strengths": strengths,
        "missing_keywords": missing,
        "likely_probes": likely_probes,
        "values_language": values or ["ownership", "collaboration"],
        "interview_format_prediction": prediction,
    }


def generate_question_bank(role: str, company: str, parsed: dict[str, Any]) -> list[dict[str, Any]]:
    q: list[dict[str, Any]] = []
    def add(txt: str, qtype: str, framework: str, difficulty: int, t: int):
        q.append({
            "question_text": txt,
            "question_type": qtype,
            "why_asked": f"Interviewers are testing decision quality and role-fit for {role} at {company}.",
            "framework": framework,
            "model_answer": f"In my recent role, I handled this by aligning goals, clarifying ownership, and delivering measurable results tied to {company}'s needs.",
            "what_not_to_say": "Avoid vague claims, overuse of 'we', and missing metrics.",
            "time_guidance_seconds": t,
            "likely_followup": "What was your specific contribution versus the team?",
            "difficulty": difficulty,
        })

    for i in range(6):
        add(f"Behavioral: Tell me about a time you drove impact relevant to {role} competency #{i+1}.", "Behavioral", "STAR", 3, 120)
    for s in parsed["required_skills"][:4]:
        add(f"Technical/Functional: Walk through how you've used {s} in production decisions.", "Technical", "Direct", 4, 150)
    for i in range(4):
        add(f"Situational: You're in week one at {company} and face responsibility #{i+1}. What do you do first?", "Situational", "SOAR", 4, 120)
    for i in range(3):
        add(f"Company-Specific: Why {company}, and how do you align to our values in scenario #{i+1}?", "Company-Specific", "Direct", 2, 90)
    for g in parsed["skill_gaps"][:3] or ["missing requirement"]*3:
        add(f"Curveball: Your background appears light on {g}. Why should we still hire you?", "Curveball", "PREP", 5, 120)
    add("Opening: Walk me through your background in a crisp narrative arc.", "Opening", "Narrative", 2, 90)
    add("Opening: What should we know about your trajectory in the first 60 seconds?", "Opening", "Narrative", 2, 60)
    for i in range(3):
        add(f"Closing: What would you ask the panel as question #{i+1}?", "Closing", "Direct", 2, 45)
    return q


def auth_user() -> sqlite3.Row | None:
    token = request.cookies.get("seatvio_token")
    if not token:
        return None
    with get_db() as conn:
        row = conn.execute(
            "SELECT u.* FROM auth_sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires_at > ?",
            (token, datetime.utcnow().isoformat()),
        ).fetchone()
    return row


def require_user() -> sqlite3.Row:
    user = auth_user()
    if not user:
        raise PermissionError("Please sign in first.")
    return user


def create_app() -> Flask:
    init_db()
    app = Flask(__name__)

    @app.get("/")
    def home():
        return (BASE / "templates/index.html").read_text(encoding="utf-8")

    @app.get("/static/app.js")
    def js():
        return make_response((BASE / "static/app.js").read_text(encoding="utf-8"), 200, {"Content-Type": "application/javascript"})

    @app.get("/static/styles.css")
    def css():
        return make_response((BASE / "static/styles.css").read_text(encoding="utf-8"), 200, {"Content-Type": "text/css"})

    @app.post("/api/auth/signup")
    def signup():
        payload = request.get_json(force=True)
        email = payload.get("email", "").strip().lower()
        password = payload.get("password", "")
        if len(password) < 8:
            return jsonify({"error": "Password must be at least 8 characters."}), 400
        if "@" not in email:
            return jsonify({"error": "Please enter a valid email."}), 400
        with get_db() as conn:
            exists = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
            if exists:
                return jsonify({"error": "Email already exists."}), 400
            conn.execute(
                "INSERT INTO users(email,password_hash,email_verified,full_name,created_at) VALUES(?,?,?,?,?)",
                (email, hash_password(password), 1, payload.get("full_name", ""), datetime.utcnow().isoformat()),
            )
            uid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            conn.execute("INSERT INTO user_profiles(user_id,anxiety_level,notifications_json) VALUES(?,?,?)", (uid, 5, json.dumps({"weekly": True})))
        return jsonify({"ok": True})

    @app.post("/api/auth/login")
    def login():
        payload = request.get_json(force=True)
        email = payload.get("email", "").strip().lower()
        with get_db() as conn:
            user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if not user or user["password_hash"] != hash_password(payload.get("password", "")):
                return jsonify({"error": "Invalid credentials."}), 401
            token = secrets.token_urlsafe(32)
            expires = (datetime.utcnow() + timedelta(days=SESSION_TTL_DAYS)).isoformat()
            conn.execute("INSERT INTO auth_sessions(token,user_id,expires_at) VALUES(?,?,?)", (token, user["id"], expires))
        resp = jsonify({"ok": True, "user": {"id": user["id"], "email": user["email"], "name": user["full_name"]}})
        resp.set_cookie("seatvio_token", token, httponly=True, samesite="Lax", secure=False)
        return resp

    @app.post("/api/auth/logout")
    def logout():
        token = request.cookies.get("seatvio_token")
        if token:
            with get_db() as conn:
                conn.execute("DELETE FROM auth_sessions WHERE token=?", (token,))
        resp = jsonify({"ok": True})
        resp.delete_cookie("seatvio_token")
        return resp

    @app.get("/api/me")
    def me():
        user = auth_user()
        if not user:
            return jsonify({"authenticated": False})
        with get_db() as conn:
            profile = conn.execute("SELECT * FROM user_profiles WHERE user_id=?", (user["id"],)).fetchone()
        return jsonify({"authenticated": True, "user": dict(user), "profile": dict(profile) if profile else None})

    @app.post("/api/onboarding")
    def onboarding():
        try:
            user = require_user()
        except PermissionError as e:
            return jsonify({"error": str(e)}), 401
        p = request.get_json(force=True)
        with get_db() as conn:
            conn.execute(
                """UPDATE user_profiles SET current_role=?, years_experience=?, current_industry=?, target_industry=?,
                   work_arrangement=?, anxiety_level=?, interview_difficulty_text=?, linkedin_url=?, portfolio_url=?, onboarding_complete=1
                   WHERE user_id=?""",
                (
                    p.get("current_role", ""), p.get("years_experience", "0-1"), p.get("current_industry", ""),
                    p.get("target_industry", ""), p.get("work_arrangement", "Remote"), int(p.get("anxiety_level", 5)),
                    p.get("interview_difficulty_text", ""), p.get("linkedin_url", ""), p.get("portfolio_url", ""), user["id"],
                ),
            )
        return jsonify({"ok": True})

    @app.post("/api/applications")
    def create_application():
        try:
            user = require_user()
        except PermissionError as e:
            return jsonify({"error": str(e)}), 401
        p = request.get_json(force=True)
        parsed = parse_resume_and_jd(p["resume_text"], p["jd_text"])
        with get_db() as conn:
            conn.execute(
                """INSERT INTO applications(user_id,company_name,job_title,stage,jd_text,resume_text,alignment_score,
                required_skills_json,preferred_skills_json,skill_gaps_json,strengths_json,missing_keywords_json,likely_probes_json,
                values_language_json,interview_format_prediction,real_interview_date,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    user["id"], p["company_name"], p["job_title"], p.get("stage", "Applied"), p["jd_text"], p["resume_text"], parsed["alignment_score"],
                    json.dumps(parsed["required_skills"]), json.dumps(parsed["preferred_skills"]), json.dumps(parsed["skill_gaps"]),
                    json.dumps(parsed["strengths"]), json.dumps(parsed["missing_keywords"]), json.dumps(parsed["likely_probes"]),
                    json.dumps(parsed["values_language"]), parsed["interview_format_prediction"], p.get("real_interview_date", ""), datetime.utcnow().isoformat(),
                ),
            )
            app_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
            for item in generate_question_bank(p["job_title"], p["company_name"], parsed):
                conn.execute(
                    """INSERT INTO questions(application_id,question_text,question_type,why_asked,framework,model_answer,what_not_to_say,time_guidance_seconds,likely_followup,difficulty)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""",
                    (
                        app_id,
                        item["question_text"],
                        item["question_type"],
                        item["why_asked"],
                        item["framework"],
                        item["model_answer"],
                        item["what_not_to_say"],
                        item["time_guidance_seconds"],
                        item["likely_followup"],
                        item["difficulty"],
                    ),
                )
        return jsonify({"ok": True, "application_id": app_id, "parsed": parsed})

    @app.get("/api/applications")
    def list_applications():
        try:
            user = require_user()
        except PermissionError as e:
            return jsonify({"error": str(e)}), 401
        with get_db() as conn:
            rows = conn.execute("SELECT * FROM applications WHERE user_id=? ORDER BY created_at DESC", (user["id"],)).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["skill_gaps"] = json.loads(d["skill_gaps_json"])
                d["strengths"] = json.loads(d["strengths_json"])
                d["missing_keywords"] = json.loads(d["missing_keywords_json"])
                q_count = conn.execute("SELECT COUNT(*) FROM questions WHERE application_id=?", (r["id"],)).fetchone()[0]
                s_count = conn.execute("SELECT COUNT(*) FROM interview_sessions WHERE application_id=?", (r["id"],)).fetchone()[0]
                d["readiness_score"] = min(100, int((q_count * 2 + s_count * 12)))
                result.append(d)
        return jsonify(result)

    @app.get("/api/applications/<int:app_id>/prepare")
    def prepare(app_id: int):
        try:
            user = require_user()
        except PermissionError as e:
            return jsonify({"error": str(e)}), 401
        with get_db() as conn:
            a = conn.execute("SELECT * FROM applications WHERE id=? AND user_id=?", (app_id, user["id"])).fetchone()
            if not a:
                return jsonify({"error": "Application not found."}), 404
            q = conn.execute("SELECT * FROM questions WHERE application_id=?", (app_id,)).fetchall()
            ans = conn.execute(
                "SELECT ua.*, q.question_text FROM user_answers ua JOIN questions q ON q.id=ua.question_id WHERE ua.user_id=? AND q.application_id=? ORDER BY ua.created_at DESC",
                (user["id"], app_id),
            ).fetchall()
        return jsonify({"application": dict(a), "questions": [dict(x) for x in q], "answers": [dict(x) for x in ans]})

    @app.post("/api/answers")
    def save_answer():
        try:
            user = require_user()
        except PermissionError as e:
            return jsonify({"error": str(e)}), 401
        p = request.get_json(force=True)
        answer = p["answer_text"]
        wc = len(answer.split())
        flags: list[str] = []
        for phrase in ["i think", "i feel like", "kind of", "sort of", "maybe", "i'm not sure"]:
            if phrase in answer.lower():
                flags.append(f"Uncertain language detected: '{phrase}'")
        if " we " in f" {answer.lower()} " and " i " not in f" {answer.lower()} ":
            flags.append("Clarify personal ownership (you used 'we' without 'I').")
        if wc > 100 and not re.search(r"\b\d+%?|\b\d+\b", answer):
            flags.append("Missing quantification: add measurable outcome.")
        status = "Ready" if int(p.get("confidence_rating", 3)) >= 4 else "Rehearsing"
        with get_db() as conn:
            conn.execute(
                "INSERT INTO user_answers(user_id,question_id,answer_text,confidence_rating,status,practice_count,is_favorite,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (user["id"], int(p["question_id"]), answer, int(p.get("confidence_rating", 3)), status, int(p.get("practice_count", 1)), int(bool(p.get("is_favorite", False))), datetime.utcnow().isoformat()),
            )
        return jsonify({"ok": True, "analysis": {"word_count": wc, "estimated_seconds": int((wc/130)*60), "flags": flags}})

    @app.post("/api/sessions")
    def create_session():
        try:
            user = require_user()
        except PermissionError as e:
            return jsonify({"error": str(e)}), 401
        p = request.get_json(force=True)
        transcript = p.get("transcript", "")
        weak = sum(1 for x in ["i think", "not sure", "maybe", "kind of"] if x in transcript.lower())
        dim = {
            "answer_quality": max(40, 86 - weak * 8),
            "delivery_confidence": max(35, 84 - weak * 7),
            "pressure_recovery": max(30, 82 - weak * 9),
            "company_fit_language": max(35, 80 - weak * 6),
            "listening_accuracy": max(40, 85 - weak * 7),
        }
        hiring = int(sum(dim.values()) / len(dim))
        analysis = {
            "moment_map": [
                {"t": "00:02:15", "color": "green", "note": "Strong ownership + metric."},
                {"t": "00:09:40", "color": "yellow", "note": "Started vague, recovered with specifics."},
                {"t": "00:16:20", "color": "red", "note": "Filled silence and retreated under pushback."},
            ],
            "dimension_scores": dim,
            "hiring_probability": hiring,
            "would_advance": "Yes" if hiring >= 70 else "No",
            "next_targets": [
                "Eliminate uncertainty language in behavioral answers.",
                "Add one measurable outcome in every major story.",
                "Hold silence for 2 seconds before adding follow-up detail.",
            ],
            "coach_audio_script": "Let's break down three moments from this session and what to change before your next round.",
        }
        with get_db() as conn:
            conn.execute(
                "INSERT INTO interview_sessions(user_id,application_id,stage,intensity,duration_minutes,format,characters_json,transcript,status,analysis_json,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    user["id"], int(p["application_id"]), p.get("stage", "First Round"), p.get("intensity", "Standard"), int(p.get("duration_minutes", 45)), p.get("format", "Panel"),
                    json.dumps(p.get("characters", ["Skeptic", "Friendly Champion", "Silent Observer"])), transcript, "Completed", json.dumps(analysis), datetime.utcnow().isoformat(),
                ),
            )
            sid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        return jsonify({"ok": True, "session_id": sid, "analysis": analysis})

    @app.get("/api/sessions/history")
    def session_history():
        try:
            user = require_user()
        except PermissionError as e:
            return jsonify({"error": str(e)}), 401
        with get_db() as conn:
            rows = conn.execute(
                """SELECT s.*, a.company_name, a.job_title FROM interview_sessions s
                   JOIN applications a ON a.id=s.application_id
                   WHERE s.user_id=? ORDER BY s.created_at DESC""",
                (user["id"],),
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["analysis"] = json.loads(d["analysis_json"] or "{}")
            out.append(d)
        return jsonify(out)

    @app.get("/api/observe/<int:session_id>")
    def observe(session_id: int):
        try:
            user = require_user()
        except PermissionError as e:
            return jsonify({"error": str(e)}), 401
        with get_db() as conn:
            s = conn.execute("SELECT * FROM interview_sessions WHERE id=? AND user_id=?", (session_id, user["id"])).fetchone()
            if not s:
                return jsonify({"error": "Session not found."}), 404
        perfect = [
            "Direct opening with role-fit in first 12 seconds.",
            "Specific ownership and metric on each claim.",
            "Held silence under skepticism and responded with evidence.",
            "Closed with tailored strategic panel questions.",
        ]
        caution = [
            "Overly long opener with weak positioning.",
            "Vague collaboration claims without personal ownership.",
            "Retreated under pushback and introduced uncertainty.",
            "Generic close without role-specific questions.",
        ]
        return jsonify({"perfect_run": perfect, "cautionary_run": caution, "split_view": [{"perfect": p, "caution": c} for p, c in zip(perfect, caution)]})

    @app.get('/api/metrics')
    def metrics():
        try:
            user = require_user()
        except PermissionError as e:
            return jsonify({"error": str(e)}), 401
        with get_db() as conn:
            sessions = conn.execute("SELECT analysis_json FROM interview_sessions WHERE user_id=?", (user['id'],)).fetchall()
        scores = [json.loads(x['analysis_json'] or '{}').get('hiring_probability', 0) for x in sessions]
        improvement = (scores[-1] - scores[0]) if len(scores) > 1 else 0
        return jsonify({
            "sessions_per_month_target": "5+",
            "avg_hiring_probability": int(sum(scores)/len(scores)) if scores else 0,
            "improvement_over_time": improvement,
            "session_count": len(scores),
        })

    return app


app = create_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=False)
