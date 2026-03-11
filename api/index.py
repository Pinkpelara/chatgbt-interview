"""Vercel web entrypoint (Flask WSGI app).

This exposes a standard `app` object for @vercel/python so the project is
usable fully over the web without running a local process.
"""

from __future__ import annotations

import random

from flask import Flask, jsonify, request, Response

from app import (
    ARCHETYPES,
    FRAMEWORK_LIBRARY,
    build_debrief,
    compute_match,
    db,
    index_html,
    init_db,
    parse_skills,
    question_bank,
)
from datetime import datetime
import json

init_db()
app = Flask(__name__)


@app.get("/")
def home() -> Response:
    return Response(index_html(), mimetype="text/html")


@app.get("/static/app.js")
def static_js() -> Response:
    with open("static/app.js", "r", encoding="utf-8") as f:
        return Response(f.read(), mimetype="application/javascript")


@app.get("/static/styles.css")
def static_css() -> Response:
    with open("static/styles.css", "r", encoding="utf-8") as f:
        return Response(f.read(), mimetype="text/css")


@app.get("/api/profile")
def get_profile():
    with db() as conn:
        row = conn.execute("SELECT * FROM users ORDER BY id LIMIT 1").fetchone()
    return jsonify(dict(row))


@app.post("/api/profile")
def update_profile():
    payload = request.get_json(force=True, silent=True) or {}
    with db() as conn:
        conn.execute(
            "UPDATE users SET full_name=?, anxiety_level=?, years_experience=?, target_roles=?, interview_date=?, plan=?, notifications_enabled=? WHERE id=(SELECT id FROM users ORDER BY id LIMIT 1)",
            (
                payload.get("full_name", ""),
                int(payload.get("anxiety_level", 5)),
                int(payload.get("years_experience", 0)),
                payload.get("target_roles", ""),
                payload.get("interview_date", ""),
                payload.get("plan", "free"),
                1 if str(payload.get("notifications_enabled", "")).lower() in {"1", "true", "on"} else 0,
            ),
        )
    return jsonify({"ok": True})


@app.get("/api/applications")
def list_applications():
    with db() as conn:
        rows = conn.execute("SELECT * FROM applications ORDER BY created_at DESC").fetchall()
    return jsonify([dict(r) for r in rows])


@app.post("/api/applications")
def create_application():
    payload = request.get_json(force=True)
    resume, jd = payload["resume_text"], payload["jd_text"]
    skills = parse_skills(resume + " " + jd)
    match = compute_match(resume, jd)
    with db() as conn:
        conn.execute(
            "INSERT INTO applications(user_id,company,role,stage,resume_text,jd_text,match_score,skills_json,created_at) VALUES(1,?,?,?,?,?,?,?,?)",
            (
                payload["company"],
                payload["role"],
                payload.get("stage", "Phone Screen"),
                resume,
                jd,
                match,
                ",".join(skills),
                datetime.utcnow().isoformat(),
            ),
        )
    return jsonify({"ok": True, "match_score": match, "skills": skills})


@app.get("/api/prepare/<int:aid>")
def prepare(aid: int):
    with db() as conn:
        a = conn.execute("SELECT * FROM applications WHERE id=?", (aid,)).fetchone()
        ans = conn.execute("SELECT * FROM answers WHERE application_id=?", (aid,)).fetchall()
    if not a:
        return jsonify({"error": "Application not found"}), 404
    return jsonify({"application": dict(a), "questions": question_bank(a), "answers": [dict(x) for x in ans], "frameworks": FRAMEWORK_LIBRARY})


@app.post("/api/answers")
def save_answer():
    payload = request.get_json(force=True)
    with db() as conn:
        conn.execute(
            "INSERT INTO answers(application_id,question,answer,confidence,last_reviewed) VALUES(?,?,?,?,?)",
            (
                int(payload["application_id"]),
                payload["question"],
                payload["answer"],
                int(payload.get("confidence", 50)),
                datetime.utcnow().isoformat(),
            ),
        )
    return jsonify({"ok": True})


@app.post("/api/perform")
def perform():
    payload = request.get_json(force=True)
    debrief = build_debrief(payload["transcript"])
    with db() as conn:
        conn.execute(
            "INSERT INTO sessions(application_id,format,archetype,transcript,debrief_json,created_at) VALUES(?,?,?,?,?,?)",
            (
                int(payload["application_id"]),
                payload.get("format", "One-on-One"),
                payload.get("archetype", random.choice(ARCHETYPES)),
                payload["transcript"],
                json.dumps(debrief),
                datetime.utcnow().isoformat(),
            ),
        )
        sid = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    return jsonify({"ok": True, "session_id": sid, "debrief": debrief})


@app.get("/api/observe/<int:aid>")
def observe(aid: int):
    with db() as conn:
        a = conn.execute("SELECT * FROM applications WHERE id=?", (aid,)).fetchone()
    if not a:
        return jsonify({"error": "Application not found"}), 404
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
    return jsonify({"perfect": perfect, "cautionary": caution, "split_view": list(zip(perfect, caution))})


@app.get("/api/history")
def history():
    with db() as conn:
        rows = conn.execute("SELECT * FROM sessions ORDER BY created_at DESC").fetchall()
    return jsonify([dict(r) for r in rows])
