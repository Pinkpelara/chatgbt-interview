# Seatvio web-app service

Web frontend for all Seatvio pages in the unified spec.

## Implemented page map (baseline)
- `/` landing page
- `/signup`, `/signin`, `/verify`, `/forgot-password`, `/reset-password`
- `/onboarding`
- `/dashboard`
- `/applications/new`
- `/applications/:id`
- `/applications/:id/questions`
- `/applications/:id/flashcards`
- `/applications/:id/interview/setup`
- `/applications/:id/interview/briefing`
- `/applications/:id/interview/live`
- `/sessions/:id/debrief`
- `/applications/:id/observe`
- `/pressure-lab`
- `/settings`
- `/sessions`
- `/sessions/:id/share`

This repository includes a static web baseline in `public/index.html` and route simulation in `src/routes.ts` for immediate web deployment iteration.
