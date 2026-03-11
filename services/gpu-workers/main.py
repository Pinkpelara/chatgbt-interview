from __future__ import annotations

import io
import wave
from flask import Flask, Response, jsonify, request

app = Flask(__name__)

@app.post('/transcribe')
def transcribe():
    return jsonify({'text': 'Mock transcription of candidate speech', 'segments': []})

@app.post('/generate')
def generate():
    data = request.get_json(force=True)
    full = 'Mock generated response for interviewer turn.'
    return jsonify({'done': True, 'full_text': full, 'echo_messages': len(data.get('messages', []))})

@app.post('/synthesize')
def synthesize():
    sr = 16000
    duration = 2
    samples = b'\x00\x00' * sr * duration
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(samples)
    return Response(buf.getvalue(), mimetype='audio/wav')

@app.post('/animate')
def animate():
    return jsonify({'frames': [], 'note': 'Level 3 animation stub'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8300)
