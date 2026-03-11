from __future__ import annotations

from flask import Flask, jsonify, request

app = Flask(__name__)

@app.post('/tasks/parse-resume')
def parse_resume():
    text = request.get_json(force=True).get('resume_text', '')
    return jsonify({'career_timeline': [], 'top_skills': text.split()[:12], 'experience_gaps': [], 'achievements': [], 'education': [], 'career_transitions': []})

@app.post('/tasks/parse-jd')
def parse_jd():
    text = request.get_json(force=True).get('jd_text', '')
    return jsonify({'required_skills': text.split()[:10], 'preferred_skills': text.split()[10:18], 'responsibilities': text.split()[:8], 'seniority_level': 'mid', 'values_language': ['ownership','collaboration'], 'red_flag_areas': [], 'interview_format_prediction': 'mixed'})

@app.post('/tasks/alignment')
def alignment():
    return jsonify({'score': 72, 'skill_gaps': [], 'strengths': [], 'missing_keywords': [], 'probe_areas': []})

@app.post('/tasks/generate-questions')
def generate_questions():
    return jsonify({'questions_generated': 25})

@app.post('/tasks/analyze-answer')
def analyze_answer():
    return jsonify({'strengths': [], 'issues': [], 'missing_elements': [], 'score_structure': 7, 'score_specificity': 7, 'score_confidence': 6, 'score_overall': 7, 'verdict': 'Good start with room to sharpen.'})

@app.post('/tasks/generate-debrief')
def debrief():
    return jsonify({'moment_map': [], 'hiring_probability': 74, 'next_targets': []})

@app.post('/tasks/generate-observe')
def observe():
    return jsonify({'perfect': {}, 'cautionary': {}})

@app.post('/tasks/generate-countdown')
def countdown():
    return jsonify({'plan': []})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8100)
