# Seatvio app build

This repository now includes a runnable implementation of the Seatvio interview simulation platform spec.

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://localhost:8000`.

## Implemented feature coverage

- Onboarding and profile state with anxiety calibration, plan, interview date, and notification settings.
- Application setup with resume + JD parsing, extracted skills, and match score.
- Prepare module with generated question bank, answer builder storage, confidence tracking, and framework library.
- Perform module with interview format and archetype selection, session transcript handling, and generated debrief (Moment Map, scores, hiring probability, targets, coach script).
- Observe module with perfect/cautionary run generation and split-view data.
- Session history endpoint for progress tracking.
- Additional feature representation: Pressure Lab, salary negotiation simulator hooks, countdown mode context, debrief card support note.
- Product naming and no third-party auth constraints reflected in UI and architecture choices.

## Notes

- Real-time WebRTC/STT/TTS/avatar rendering in the PRD requires specialized infra/GPUs; this app scaffolds all product flows and data structures and provides deterministic simulation behavior for local development.
