# Seatvio — AI Interview Simulation Platform

So real, you'll get nervous.

This codebase now provides a **professional web-first implementation baseline** aligned to the Seatvio PRD structure:

- Secure email/password auth flow (no third-party sign-in)
- Mandatory onboarding fields and anxiety calibration
- Application-centric architecture (all sessions tied to an Application)
- Resume/JD parsing outputs (alignment, gaps, strengths, probes, values language)
- Auto-generated question bank by category and role/company context
- Prepare workflows with answer analysis flags and confidence/status tracking
- Perform session capture + debrief artifacts (moment map, 5 dimension scores, hiring probability, next targets)
- Observe perfect/cautionary runs with split-view payload
- Session history and product metrics endpoint

## Deploy (Vercel web)

1. Import repo in Vercel.
2. Framework preset: **Other**.
3. Leave build/output fields empty.
4. Deploy.

`api/index.py` exposes Flask `app` for Vercel.

## Runtime note

SQLite is stored at `/tmp/seatvio.db` on Vercel and is ephemeral across cold starts.
For durable production persistence, swap storage to managed Postgres.

## Local run (optional)

```bash
pip install -r requirements.txt
python app.py
```

Open `http://localhost:8000`.
