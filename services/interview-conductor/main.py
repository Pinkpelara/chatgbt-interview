"""Seatvio interview-conductor service.
Implements conversation loop contract and archetype silence defaults.
"""

from __future__ import annotations

from flask import Flask, jsonify, request

SILENCE_SECONDS = {
    'Skeptic': (3, 4),
    'Friendly Champion': (1, 2),
    'Technical Griller': (4, 5),
    'Distracted Senior': (1, 8),
    'Culture Fit Assessor': (2, 3),
    'Silent Observer': (0, 0),
}

app = Flask(__name__)

@app.get('/health')
def health():
    return jsonify({'ok': True})

@app.post('/orchestrate/start')
def start():
    payload = request.get_json(force=True)
    return jsonify({'session_id': payload.get('session_id'), 'state': 'briefing', 'silence_table': SILENCE_SECONDS})

@app.post('/orchestrate/turn')
def turn():
    p = request.get_json(force=True)
    archetype = p.get('archetype', 'Skeptic')
    silence = SILENCE_SECONDS.get(archetype, (2,3))
    return jsonify({'next_action': 'ask_followup', 'archetype': archetype, 'silence_seconds': silence, 'expression_state': 'thinking'})

@app.post('/orchestrate/end')
def end():
    return jsonify({'state': 'completed'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8200)
