# Seatvio app build

This repository now includes a runnable implementation of the Seatvio interview simulation platform spec.

## Run locally

```bash
python app.py
```

Open `http://localhost:8000`.

## Deploy on Vercel

This project now includes Vercel serverless configuration:

- `api/index.py` as the Vercel Python entrypoint.
- `vercel.json` routing all requests to the Python handler.
- SQLite path automatically switches to `/tmp/seatvio.db` when running on Vercel (`VERCEL` env detected), because the deployment filesystem is read-only outside `/tmp`.

Deploy steps:

1. Import repo in Vercel.
2. Framework preset: **Other**.
3. Build command: leave empty.
4. Output directory: leave empty.
5. Deploy.

If you were seeing `404 NOT_FOUND`, that typically means Vercel had no valid serverless entrypoint or route mapping for `/`.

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
