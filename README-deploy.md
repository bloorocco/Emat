README — Deploying this app (Render, Railway, Fly.io)

This document contains copy/paste-ready steps and recommended settings to deploy the FastAPI app in this repository to Render (primary), plus short notes for Railway and Fly.io.

1) Pre-requisites
- Push this repository to GitHub (private or public). Note: .env must not contain secrets.
- Ensure `Procfile` and `requirements.txt` are present (they are in this repo). If you prefer containers, `Dockerfile` is available.

2) Files included in repo
- Procfile — start command (gunicorn with Uvicorn worker). Renders uses `$PORT`.
- Dockerfile — multi-stage build (optional).
- .env.example — template for local env vars.

3) Minimal health endpoints (already included in app)
- GET /health — basic liveness + vehicles_count
- GET /health/env — lists missing required environment variables
- GET /ready — readiness probe which ensures the data directory is writable

4) Render.com — step-by-step (recommended)
A. Create a Render account and connect your GitHub account.
B. In Render dashboard -> New -> Web Service
   - Connect GitHub -> select this repository -> branch `main` (or your chosen branch)
   - Environment: choose "Docker" if you want to use the provided Dockerfile. Otherwise choose "Python".
   - Region: choose closest region
   - Instance Type: choose according to expected traffic (Starter/Standard)
   - Build Command:
     - If using Docker: leave blank.
     - If not using Docker (Python buildpacks): leave blank; Render will detect and run `pip install -r requirements.txt`.
   - Start Command: (copy exactly)
     gunicorn -k uvicorn.workers.UvicornWorker main:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120 --log-file -
C. Environment:
   - In the Render service dashboard, open "Environment" -> "Environment Variables" and add variables from `.env.example` with real values (SECRET_KEY, DATABASE_URL, ADMIN_USER, ADMIN_PASSWORD, etc.).
   - If you prefer a managed Postgres, add Render "PostgreSQL" from Add-ons and link it to the service — it will create `DATABASE_URL` for you.
D. Health check / Readiness
   - Set Health Check Path to `/health` and/or `/ready`.
E. Deploy
   - Click Create Service (or Deploy). Monitor the Build logs in Render.
F. Post-deploy checks
   - Visit: https://<your-service>.onrender.com
   - Verify HTTPS is active (browser lock icon).
   - Verify health endpoints:
     curl -I https://<your-service>.onrender.com
     curl https://<your-service>.onrender.com/health
     curl https://<your-service>.onrender.com/health/env
   - Check the logs in Render dashboard for application startup messages.

5) Custom domain + Let's Encrypt
- In Render dashboard -> Service -> Settings -> Custom Domains -> Add Domain.
- Follow DNS instructions (CNAME or A records). After DNS changes propagate, Render will automatically provision a Let's Encrypt certificate for the domain.
- Confirm HTTPS works by visiting `https://yourdomain.com`.

6) Environment and persistence notes
- Do NOT use SQLite for a multi-instance production service. Use Postgres:
  - Create a Postgres managed DB (Render, Railway, or other provider).
  - Set `DATABASE_URL` to the provided connection string.
- If you must use SQLite temporarily, ensure persistent disk or single instance; otherwise data may be lost on restarts.

7) CI/CD and Auto-deploy
- Render auto-deploys by default on pushes to the configured branch. Use GitHub PRs and CI (GitHub Actions) to run tests before merging.
- To rollback: Render provides a "Deploys" view where you can pick a previous successful deploy and rollback.

8) Troubleshooting common errors
- "failed to bind port": ensure start command uses `$PORT` not a hard-coded port
- "ModuleNotFoundError: No module named 'main'": check the module path in start command; if your app file is `app.py` and exports `app`, use `app:app` instead of `main:app`.
- "Form data requires 'python-multipart'": add `python-multipart` to `requirements.txt`.
- Pydantic/SQLModel mismatch: pin `pydantic` to 1.x if using `sqlmodel==0.0.9`.

9) Optional: Railway.app and Fly.io
- Railway: Connect GitHub, create a Web Service, add Postgres plugin, set environment variables, use the same start command. Railway UI exposes logs and allows domain mapping.
- Fly.io: Install `flyctl`, run `fly launch` (it will create `fly.toml`), deploy with `fly deploy`. Fly supports volumes for persistent storage but prefer Postgres for DB.

10) SQLite -> Postgres migration (short)
- Create target Postgres and set `DATABASE_URL` in Render.
- Run `python scripts/copy_sqlite_to_postgres.py` (create script) that opens both engines and copies rows using SQLModel sessions. Test counts before switching.

11) Quick checklist for first deployment
- Push code to GitHub.
- Create Render Web Service and set env vars.
- Deploy and expect logs showing pip install, worker boot, and "Application startup complete.".
- Test `/health` and app root.

12) Rollback procedure
- Use Render's Deploys UI to roll back to a previous deploy, or revert the commit in Git and push.
- If DB schema changed, restore DB from backups.

If you'd like, I will:
- commit this `README-deploy.md` to the repo now and mark the todo completed (I will do that unless you say otherwise).
- optionally create the `scripts/copy_sqlite_to_postgres.py` migration helper.

Which would you like next?