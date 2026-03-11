# SEATVIO — Unified Multi-Service Build (v4-aligned baseline)

Tagline: **So real, you'll get nervous.**

This repository has been restructured into the 6-service architecture from the unified Seatvio specification:

- `services/web-app`
- `services/api-server`
- `services/ai-engine`
- `services/interview-conductor`
- `services/gpu-workers`
- `services/media-relay`

And shared packages:

- `packages/shared/types`
- `packages/shared/constants`
- `packages/prompts/*`
- `packages/db/migrations`

## What is implemented now

- Full relational schema migration file covering all tables in the unified spec (`001_init.sql`).
- API server with endpoints for auth, profile, applications, questions, answers, sessions, observe, subscription, countdown.
- Service stubs for ai-engine, interview-conductor, gpu-workers, media-relay with contract-compatible endpoints.
- Constants and prompt assets as first-class versioned files.
- Docker Compose service topology for local orchestration and GPU override profile.

## Run (service-by-service)

```bash
python services/api-server/main.py
python services/ai-engine/main.py
python services/interview-conductor/main.py
python services/gpu-workers/main.py
python services/media-relay/main.py
```

## Vercel note

The existing `api/index.py` entrypoint still supports web deployment and imports the root Flask app. For strict service deployment, host each `services/*` component independently.
