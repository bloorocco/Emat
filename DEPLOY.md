Deployment notes — Gunicorn + Uvicorn

Quick start (Docker)

1. Build

   docker build -t emat:latest .

2. Run (map port or let platform set $PORT)

   docker run -e PORT=8000 -p 8000:8000 emat:latest

Procfile (platforms like Heroku / Render / Railway)

web: gunicorn -k uvicorn.workers.UvicornWorker app:app --bind 0.0.0.0:$PORT --workers 3 --timeout 120

Systemd (example)

- Copy `deploy/gunicorn.service` to `/etc/systemd/system/gunicorn-emat.service`
- Edit `WorkingDirectory` and `ExecStart` to match your deployment path and virtualenv
- sudo systemctl daemon-reload
- sudo systemctl enable --now gunicorn-emat

Notes and recommendations

- Use at least (2 x CPU) workers rule for Gunicorn: e.g. (2 * CPUs) + 1.
- Tune --timeout and --graceful-timeout to match request behavior. For long polling or WS, prefer async workers (uvicorn worker supports websockets).
- For static assets, serve via a CDN or the platform's static asset mechanism. The app mounts `ui/` via StaticFiles — in production it's often better to serve compiled/packaged frontend from a CDN.
- Persisted JSON files (e.g., `ui/assets/eld_reports.json`, `ui/assets/vehicles.json`) are fine for demo but not for production. Use SQLite/MySQL/Postgres and SQLModel.

Environment variables to set

- EMAT_ADMIN_CODE - admin login code
- EMAT_TERMINAL_CODE - terminal login code
- EMAT_ALLOWED_TERMINALS - comma-separated list
- EMAT_SECURE_COOKIES - set to 1 in HTTPS environments
- DATABASE_URL - if you migrate to SQLModel/SQLite/Postgres

Examples for Render

- Use Dockerfile or the Procfile above. If using Docker, Render will build and run the Dockerfile. If using the native environment, set the `Start Command` to the Procfile command above.

Examples for Fly.io

- Use the Dockerfile. Ensure to set `PORT` in the fly.toml if needed and use the `http` service to map to port 8000.

Examples for Railway

- Use the Procfile command for the `Start Command`, or deploy via Dockerfile. Configure environment variables in Railway's Dashboard.

Troubleshooting

- If your app fails to start, check `uvicorn_restart.log` and platform logs. On systemd, check `journalctl -u gunicorn-emat -f`.

