# Seatvio app build (web-first)

This repo is configured for **web deployment on Vercel** so you can use everything in-browser.

## Web deployment (Vercel)

1. Import this repository in Vercel.
2. Framework preset: **Other**.
3. Leave Build Command and Output Directory empty.
4. Deploy.
5. Open your Vercel deployment URL and use the app directly.

The web entrypoint is `api/index.py` (Flask WSGI app) and `vercel.json` routes all paths there.

## Important web runtime note

On Vercel serverless, SQLite is stored in `/tmp/seatvio.db`, which is **ephemeral** between cold starts. This is fine for demo/testing flows but not durable production storage.

For persistent web data, move storage to hosted Postgres/Supabase/Neon.

## Feature coverage

- Onboarding/profile with anxiety calibration, plan, interview date, notification settings.
- Application setup with resume + JD parsing, skill extraction, and match score.
- Prepare module question bank + answer persistence + confidence tracking + frameworks.
- Perform module transcript ingestion + debrief generation (scores, hiring probability, moment map, targets).
- Observe module perfect/cautionary runs + split view.
- Session history endpoint for progress tracking.
