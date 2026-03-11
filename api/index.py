"""Vercel Python serverless entrypoint.

Vercel's Python runtime supports BaseHTTPRequestHandler classes named `handler`.
We reuse the main app handler and initialize the DB on cold start.
"""

from app import Handler as handler, init_db

init_db()
