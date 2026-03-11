from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from flask import Flask, jsonify, request

BASE = Path(__file__).parent
DB_PATH = Path('/tmp/seatvio.db') if os.getenv('VERCEL') else BASE / 'seatvio.db'

SCHEMA_SQL_PATH = Path(__file__).resolve().parents[2] / 'packages/db/migrations/001_init.sql'


def db():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db() -> None:
    with db() as conn:
        conn.executescript(SCHEMA_SQL_PATH.read_text())


def hash_pw(p: str) -> str:
    import hashlib
    return hashlib.sha256(p.encode()).hexdigest()


def auth_user():
    token = request.cookies.get('seatvio_token')
    if not token:
        return None
    with db() as conn:
        return conn.execute("""SELECT u.* FROM auth_sessions s JOIN users u ON u.id=s.user_id
                               WHERE s.token=? AND s.expires_at>?""", (token, datetime.utcnow().isoformat())).fetchone()


def require_user():
    u = auth_user()
    if not u:
        raise PermissionError('Authentication required')
    return u


def parse_keywords(text: str) -> list[str]:
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    uniq = []
    for w in words:
        if w not in uniq:
            uniq.append(w)
    return uniq[:60]


app = Flask(__name__)
init_db()


@app.post('/api/auth/signup')
def signup():
    p = request.get_json(force=True)
    if len(p.get('password', '')) < 8:
        return jsonify({'error': 'Password must be at least 8 characters'}), 400
    with db() as conn:
        exists = conn.execute('SELECT id FROM users WHERE email=?', (p['email'].lower(),)).fetchone()
        if exists:
            return jsonify({'error': 'Email already exists'}), 400
        conn.execute('INSERT INTO users(id,email,password_hash,full_name,email_verified,onboarding_done,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)',
                     (secrets.token_hex(16), p['email'].lower(), hash_pw(p['password']), p.get('full_name', ''), 1, 0, datetime.utcnow().isoformat(), datetime.utcnow().isoformat()))
    return jsonify({'ok': True, 'message': 'Check your email for verification link (mocked as auto-verified).'})


@app.post('/api/auth/verify')
def verify():
    return jsonify({'ok': True})


@app.post('/api/auth/signin')
def signin():
    p = request.get_json(force=True)
    with db() as conn:
        u = conn.execute('SELECT * FROM users WHERE email=?', (p['email'].lower(),)).fetchone()
        if not u or u['password_hash'] != hash_pw(p['password']):
            return jsonify({'error': 'Invalid credentials'}), 401
        tok = secrets.token_urlsafe(32)
        exp = (datetime.utcnow() + timedelta(days=14)).isoformat()
        conn.execute('INSERT INTO auth_sessions(token,user_id,expires_at) VALUES(?,?,?)', (tok, u['id'], exp))
    r = jsonify({'ok': True, 'onboarding_done': bool(u['onboarding_done'])})
    r.set_cookie('seatvio_token', tok, httponly=True, samesite='Lax')
    return r


@app.post('/api/auth/signout')
def signout():
    tok = request.cookies.get('seatvio_token')
    if tok:
        with db() as conn:
            conn.execute('DELETE FROM auth_sessions WHERE token=?', (tok,))
    r = jsonify({'ok': True})
    r.delete_cookie('seatvio_token')
    return r


@app.post('/api/auth/forgot-password')
def forgot_password():
    return jsonify({'ok': True, 'message': 'Reset email sent (mock)'})


@app.post('/api/auth/reset-password')
def reset_password():
    return jsonify({'ok': True})


@app.get('/api/auth/me')
def me():
    u = auth_user()
    if not u:
        return jsonify({'authenticated': False})
    with db() as conn:
        p = conn.execute('SELECT * FROM user_profiles WHERE user_id=?', (u['id'],)).fetchone()
    return jsonify({'authenticated': True, 'user': dict(u), 'profile': dict(p) if p else None})


@app.post('/api/profile')
@app.put('/api/profile')
def upsert_profile():
    try:
        u = require_user()
    except PermissionError as e:
        return jsonify({'error': str(e)}), 401
    p = request.get_json(force=True)
    with db() as conn:
        exists = conn.execute('SELECT id FROM user_profiles WHERE user_id=?', (u['id'],)).fetchone()
        if exists:
            conn.execute('''UPDATE user_profiles SET anxiety_level=?,current_role=?,years_experience=?,current_industry=?,
                            target_industry=?,work_arrangement=?,interview_difficulty=?,linkedin_url=?,portfolio_url=? WHERE user_id=?''',
                         (p.get('anxiety_level', 5), p.get('current_role'), p.get('years_experience'), p.get('current_industry'), p.get('target_industry'),
                          p.get('work_arrangement'), p.get('interview_difficulty'), p.get('linkedin_url'), p.get('portfolio_url'), u['id']))
        else:
            conn.execute('''INSERT INTO user_profiles(id,user_id,anxiety_level,current_role,years_experience,current_industry,target_industry,work_arrangement,interview_difficulty,linkedin_url,portfolio_url,created_at)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''',
                         (secrets.token_hex(16), u['id'], p.get('anxiety_level', 5), p.get('current_role'), p.get('years_experience'), p.get('current_industry'),
                          p.get('target_industry'), p.get('work_arrangement'), p.get('interview_difficulty'), p.get('linkedin_url'), p.get('portfolio_url'), datetime.utcnow().isoformat()))
        conn.execute('UPDATE users SET onboarding_done=1,updated_at=? WHERE id=?', (datetime.utcnow().isoformat(), u['id']))
    return jsonify({'ok': True})


@app.get('/api/profile')
def get_profile():
    try:
        u = require_user()
    except PermissionError as e:
        return jsonify({'error': str(e)}), 401
    with db() as conn:
        p = conn.execute('SELECT * FROM user_profiles WHERE user_id=?', (u['id'],)).fetchone()
    return jsonify(dict(p) if p else {})


@app.post('/api/applications')
def create_application():
    try:
        u = require_user()
    except PermissionError as e:
        return jsonify({'error': str(e)}), 401
    p = request.get_json(force=True)
    app_id = secrets.token_hex(16)
    now = datetime.utcnow().isoformat()
    jd_kw = parse_keywords(p['jd_text'])
    rv_kw = set(parse_keywords(p['resume_text']))
    score = max(0, min(100, int((len(set(jd_kw) & rv_kw) / max(1, len(jd_kw))) * 100)))
    with db() as conn:
        conn.execute('''INSERT INTO applications(id,user_id,company_name,job_title,jd_text,resume_text,interview_stage,real_interview_date,alignment_score,readiness_score,status,created_at,updated_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                     (app_id, u['id'], p['company_name'], p['job_title'], p['jd_text'], p['resume_text'], p.get('interview_stage', 'applied'), p.get('real_interview_date'), score, 0, 'active', now, now))
        conn.execute('''INSERT INTO parsed_jds(id,application_id,required_skills,preferred_skills,responsibilities,seniority_level,values_language,red_flag_areas,interview_format_prediction,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?)''',
                     (secrets.token_hex(16), app_id, json.dumps(jd_kw[:10]), json.dumps(jd_kw[10:18]), json.dumps(jd_kw[:8]), 'mid', json.dumps([x for x in jd_kw if x in ['ownership','collaboration','impact']]), json.dumps([]), 'mixed', now))
        conn.execute('''INSERT INTO parsed_resumes(id,application_id,career_timeline,top_skills,experience_gaps,achievements,education,career_transitions,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?)''',
                     (secrets.token_hex(16), app_id, json.dumps([]), json.dumps(list(rv_kw)[:12]), json.dumps([]), json.dumps([]), json.dumps([]), json.dumps([]), now))
        conn.execute('''INSERT INTO alignment_analyses(id,application_id,score,skill_gaps,strengths,missing_keywords,probe_areas,created_at)
                        VALUES(?,?,?,?,?,?,?,?)''',
                     (secrets.token_hex(16), app_id, score, json.dumps([]), json.dumps([]), json.dumps([k for k in jd_kw if k not in rv_kw][:12]), json.dumps([]), now))
    return jsonify({'ok': True, 'application_id': app_id, 'status': 'processing'})


@app.get('/api/applications')
def list_applications():
    try:
        u = require_user()
    except PermissionError as e:
        return jsonify({'error': str(e)}), 401
    with db() as conn:
        rows = conn.execute('SELECT * FROM applications WHERE user_id=? AND status!=? ORDER BY created_at DESC', (u['id'], 'deleted')).fetchall()
    return jsonify([dict(r) for r in rows])


@app.get('/api/applications/<app_id>')
def get_application(app_id: str):
    try:
        u = require_user()
    except PermissionError as e:
        return jsonify({'error': str(e)}), 401
    with db() as conn:
        a = conn.execute('SELECT * FROM applications WHERE id=? AND user_id=?', (app_id, u['id'])).fetchone()
        if not a:
            return jsonify({'error': 'Not found'}), 404
        pr = conn.execute('SELECT * FROM parsed_resumes WHERE application_id=?', (app_id,)).fetchone()
        pj = conn.execute('SELECT * FROM parsed_jds WHERE application_id=?', (app_id,)).fetchone()
        al = conn.execute('SELECT * FROM alignment_analyses WHERE application_id=?', (app_id,)).fetchone()
    return jsonify({'application': dict(a), 'parsed_resume': dict(pr) if pr else None, 'parsed_jd': dict(pj) if pj else None, 'alignment': dict(al) if al else None})


@app.put('/api/applications/<app_id>')
def update_application(app_id: str):
    try:
        u = require_user()
    except PermissionError as e:
        return jsonify({'error': str(e)}), 401
    p = request.get_json(force=True)
    with db() as conn:
        conn.execute('UPDATE applications SET interview_stage=?, real_interview_date=?, updated_at=? WHERE id=? AND user_id=?',
                     (p.get('interview_stage'), p.get('real_interview_date'), datetime.utcnow().isoformat(), app_id, u['id']))
    return jsonify({'ok': True})


@app.delete('/api/applications/<app_id>')
def delete_application(app_id: str):
    try:
        u = require_user()
    except PermissionError as e:
        return jsonify({'error': str(e)}), 401
    with db() as conn:
        conn.execute('UPDATE applications SET status=?,updated_at=? WHERE id=? AND user_id=?', ('deleted', datetime.utcnow().isoformat(), app_id, u['id']))
    return jsonify({'ok': True})


@app.get('/api/applications/<app_id>/status')
def app_status(app_id: str):
    return jsonify({'application_id': app_id, 'status': 'completed', 'message': 'Parsing and question generation complete'})


@app.get('/api/applications/<app_id>/questions')
def list_questions(app_id: str):
    qt = request.args.get('question_type')
    with db() as conn:
        if qt:
            q = conn.execute('SELECT * FROM questions WHERE application_id=? AND question_type=? ORDER BY sort_order', (app_id, qt)).fetchall()
        else:
            q = conn.execute('SELECT * FROM questions WHERE application_id=? ORDER BY sort_order', (app_id,)).fetchall()
    return jsonify([dict(x) for x in q])


@app.get('/api/questions/<qid>')
def get_question(qid: str):
    with db() as conn:
        q = conn.execute('SELECT * FROM questions WHERE id=?', (qid,)).fetchone()
    return jsonify(dict(q) if q else {'error': 'Not found'})


@app.post('/api/questions/<qid>/answers')
def create_answer(qid: str):
    u = require_user()
    p = request.get_json(force=True)
    aid = secrets.token_hex(16)
    now = datetime.utcnow().isoformat()
    with db() as conn:
        conn.execute('''INSERT INTO user_answers(id,question_id,user_id,answer_text,audio_url,confidence_rating,status,practice_count,is_favorite,created_at,updated_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                     (aid, qid, u['id'], p['answer_text'], p.get('audio_url'), p.get('confidence_rating', 3), p.get('status', 'drafting'), p.get('practice_count', 0), int(bool(p.get('is_favorite', False))), now, now))
    return jsonify({'ok': True, 'id': aid})


@app.put('/api/answers/<aid>')
def update_answer(aid: str):
    u = require_user()
    p = request.get_json(force=True)
    with db() as conn:
        conn.execute('''UPDATE user_answers SET answer_text=?,confidence_rating=?,is_favorite=?,updated_at=?
                        WHERE id=? AND user_id=?''',
                     (p['answer_text'], p.get('confidence_rating', 3), int(bool(p.get('is_favorite', False))), datetime.utcnow().isoformat(), aid, u['id']))
    return jsonify({'ok': True})


@app.post('/api/answers/<aid>/analyze')
def analyze_answer(aid: str):
    feedback_id = secrets.token_hex(16)
    now = datetime.utcnow().isoformat()
    with db() as conn:
        conn.execute('''INSERT INTO answer_feedbacks(id,user_answer_id,strengths,issues,missing_elements,score_structure,score_specificity,score_confidence,score_overall,verdict,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
                     (feedback_id, aid, json.dumps([{'text':'Clear structure','quote_from_answer':'...'}]), json.dumps([{'text':'Needs metrics','quote_from_answer':'...','suggestion':'Add % impact'}]), json.dumps(['Specific outcome metric']), 7, 6, 6, 6, 'Solid draft with room to tighten specificity.', now))
    return jsonify({'ok': True, 'feedback_id': feedback_id})


@app.get('/api/questions/<qid>/answers')
def answers_for_question(qid: str):
    u = require_user()
    with db() as conn:
        rows = conn.execute('SELECT * FROM user_answers WHERE question_id=? AND user_id=? ORDER BY created_at DESC', (qid, u['id'])).fetchall()
    return jsonify([dict(r) for r in rows])


@app.post('/api/applications/<app_id>/sessions')
def create_session(app_id: str):
    u = require_user()
    p = request.get_json(force=True)
    sid = secrets.token_hex(16)
    stage = p.get('stage', 'first_round')
    if stage == 'phone_screen':
        chars = [{'character_id':'c1','archetype':'Friendly Champion','name':'Avery Kim','title':'Recruiter','voice_id':'warm_f1'}]
    elif stage in {'case','stress'}:
        chars = [{'character_id':'c1','archetype':'Skeptic','name':'Jordan Lee','title':'Hiring Manager','voice_id':'skeptic_m1'},
                 {'character_id':'c2','archetype':'Technical Griller','name':'Riley Chen','title':'Domain Lead','voice_id':'griller_f1'}]
    else:
        chars = [{'character_id':'c1','archetype':'Skeptic','name':'Jordan Lee','title':'Hiring Manager','voice_id':'skeptic_m1'},
                 {'character_id':'c2','archetype':'Friendly Champion','name':'Avery Kim','title':'Panelist','voice_id':'warm_f1'},
                 {'character_id':'c3','archetype':'Silent Observer','name':'Morgan Shaw','title':'Director','voice_id':'silent_m1'}]
    with db() as conn:
        conn.execute('''INSERT INTO interview_sessions(id,user_id,application_id,stage,intensity,target_duration_min,status,characters,unexpected_events,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?)''',
                     (sid, u['id'], app_id, stage, p.get('intensity','standard'), p.get('target_duration_min',45), 'pending', json.dumps(chars), json.dumps([{'type':'one_more_question','trigger_time_ms':1200000}]), datetime.utcnow().isoformat()))
    return jsonify({'ok': True, 'session_id': sid, 'characters': chars})


@app.get('/api/sessions/<sid>')
def get_session(sid: str):
    with db() as conn:
        s = conn.execute('SELECT * FROM interview_sessions WHERE id=?', (sid,)).fetchone()
    return jsonify(dict(s) if s else {'error':'Not found'})


@app.put('/api/sessions/<sid>')
def update_session(sid: str):
    p = request.get_json(force=True)
    with db() as conn:
        conn.execute('UPDATE interview_sessions SET status=? WHERE id=?', (p.get('status','in_progress'), sid))
    return jsonify({'ok': True})


@app.post('/api/sessions/<sid>/exchanges')
def add_exchange(sid: str):
    p = request.get_json(force=True)
    xid = secrets.token_hex(16)
    with db() as conn:
        conn.execute('''INSERT INTO session_exchanges(id,session_id,sequence_number,speaker,character_id,message_text,audio_url,timestamp_ms,duration_ms,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?)''',
                     (xid, sid, p['sequence_number'], p['speaker'], p.get('character_id'), p['message_text'], p.get('audio_url'), p.get('timestamp_ms',0), p.get('duration_ms',0), datetime.utcnow().isoformat()))
    return jsonify({'ok': True, 'id': xid})


@app.get('/api/sessions/<sid>/exchanges')
def get_exchanges(sid: str):
    with db() as conn:
        rows = conn.execute('SELECT * FROM session_exchanges WHERE session_id=? ORDER BY sequence_number', (sid,)).fetchall()
    return jsonify([dict(r) for r in rows])


@app.post('/api/sessions/<sid>/complete')
def complete_session(sid: str):
    now = datetime.utcnow().isoformat()
    analysis_id = secrets.token_hex(16)
    with db() as conn:
        conn.execute('UPDATE interview_sessions SET status=?,ended_at=? WHERE id=?', ('completed', now, sid))
        conn.execute('''INSERT OR REPLACE INTO session_analyses(id,session_id,moment_map,score_answer_quality,score_delivery,score_pressure,score_company_fit,score_listening,hiring_probability,would_advance,yes_reasons,no_reasons,role_comparison,next_targets,coach_script,created_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                     (analysis_id, sid, json.dumps([{'start_ms':0,'end_ms':60000,'rating':'green','coaching_note':'Strong opener','interviewer_reaction':'lightning'}]),
                      78,74,69,72,76,74,1,json.dumps(['Strong structure','Good ownership','Clear examples']),json.dumps(['Needs more metrics','Filled silence','Some hedging']),
                      'Performance is close to stage expectations with specificity gaps.',
                      json.dumps([
                          {'title':'Eliminate hedging','description':'Reduce uncertain phrases','action':'Practice 5 takes without I think','success_metric':'0 uncertain phrases'},
                          {'title':'Quantify outcomes','description':'Add metrics in every answer','action':'Attach one number per story','success_metric':'1+ metric per answer'},
                          {'title':'Hold silence','description':'Avoid over-explaining after pause','action':'Pause 2 seconds before continuing','success_metric':'No silence-filling moments'}
                      ]),
                      'Let\'s review three moments that changed your interviewer signal.', now))
    return jsonify({'ok': True})


@app.get('/api/sessions/<sid>/analysis')
def session_analysis(sid: str):
    with db() as conn:
        r = conn.execute('SELECT * FROM session_analyses WHERE session_id=?', (sid,)).fetchone()
    return jsonify(dict(r) if r else {'error':'Not ready'})


@app.post('/api/sessions/<sid>/observe')
def generate_observe(sid: str):
    with db() as conn:
        conn.execute('INSERT INTO observe_sessions(id,source_session_id,run_type,exchanges,annotations,audio_urls,created_at) VALUES(?,?,?,?,?,?,?)',
                     (secrets.token_hex(16), sid, 'perfect', json.dumps([]), json.dumps([]), json.dumps([]), datetime.utcnow().isoformat()))
        conn.execute('INSERT INTO observe_sessions(id,source_session_id,run_type,exchanges,annotations,audio_urls,created_at) VALUES(?,?,?,?,?,?,?)',
                     (secrets.token_hex(16), sid, 'cautionary', json.dumps([]), json.dumps([]), json.dumps([]), datetime.utcnow().isoformat()))
    return jsonify({'ok': True})


@app.get('/api/sessions/<sid>/observe/<run_type>')
def get_observe(sid: str, run_type: str):
    with db() as conn:
        r = conn.execute('SELECT * FROM observe_sessions WHERE source_session_id=? AND run_type=? ORDER BY created_at DESC LIMIT 1', (sid, run_type)).fetchone()
    return jsonify(dict(r) if r else {'error':'Not found'})


@app.get('/api/subscription')
def get_subscription():
    u = require_user()
    with db() as conn:
        r = conn.execute('SELECT * FROM subscriptions WHERE user_id=?', (u['id'],)).fetchone()
    if not r:
        return jsonify({'plan':'free','status':'active'})
    return jsonify(dict(r))


@app.post('/api/subscription/checkout')
def checkout():
    return jsonify({'ok': True, 'checkout_url': 'https://payments.example/checkout/mock'})


@app.post('/api/subscription/webhook')
def webhook():
    return jsonify({'ok': True})


@app.post('/api/subscription/cancel')
def cancel_sub():
    return jsonify({'ok': True})


@app.post('/api/applications/<app_id>/countdown')
def create_countdown(app_id: str):
    p = request.get_json(force=True)
    plan = []
    start = datetime.utcnow().date()
    for i in range(1, 8):
        plan.append({'day_number': i, 'date': str(start + timedelta(days=i)), 'activity': 'Pressure Lab', 'reason': 'Pressure Recovery weakest', 'completed': False})
    with db() as conn:
        conn.execute('INSERT OR REPLACE INTO countdown_plans(id,application_id,interview_date,plan_data,created_at) VALUES(?,?,?,?,?)',
                     (secrets.token_hex(16), app_id, p['interview_date'], json.dumps(plan), datetime.utcnow().isoformat()))
    return jsonify({'ok': True, 'plan': plan})


@app.get('/api/applications/<app_id>/countdown')
def get_countdown(app_id: str):
    with db() as conn:
        r = conn.execute('SELECT * FROM countdown_plans WHERE application_id=? ORDER BY created_at DESC LIMIT 1', (app_id,)).fetchone()
    return jsonify(dict(r) if r else {'error': 'Not found'})


@app.put('/api/applications/<app_id>/countdown/<int:day>')
def update_countdown_day(app_id: str, day: int):
    with db() as conn:
        r = conn.execute('SELECT * FROM countdown_plans WHERE application_id=? ORDER BY created_at DESC LIMIT 1', (app_id,)).fetchone()
        if not r:
            return jsonify({'error':'Not found'}), 404
        data = json.loads(r['plan_data'])
        for d in data:
            if d['day_number'] == day:
                d['completed'] = True
        conn.execute('UPDATE countdown_plans SET plan_data=? WHERE id=?', (json.dumps(data), r['id']))
    return jsonify({'ok': True})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
