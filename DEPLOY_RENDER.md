Deploying this FastAPI app to Render

This repository contains a small FastAPI app (served by Uvicorn). Below are concise steps to deploy to Render (or similar PaaS like Railway/Fly).

1) Prepare repository
- Ensure `requirements.txt` is up to date (it is present).
- There's a `Dockerfile` which respects `$PORT`, and there is a `Procfile` for Render/Heroku style deploys.

2) Recommended production changes (before public deployment)
- Set a secure SESSION_SECRET environment variable. Example: generate with `openssl rand -hex 32` and set this in the Render dashboard as `SESSION_SECRET`.
- Move persistent storage away from local JSON files. Use a managed Postgres service and set `DATABASE_URL` (or keep file storage but ensure a writable persistent disk is used).
- Set `COOKIE_SECURE=true` when serving HTTPS in production and verify SameSite settings.

3) Deploy on Render (quick)
- Create an account on https://render.com
- Create a new Web Service and connect your GitHub repository.
  - Branch: main (or preferred branch)
  - Environment: "Docker" if you want Render to build the Dockerfile, or "Python" with Build & Start commands.
  - Build Command (for Python services): `pip install -r requirements.txt`
  - Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
- Add Environment Variables in the Render service settings:
  - `SESSION_SECRET` = (random secret)
  - Any DB URL or other secrets you need (e.g., `DATABASE_URL`)
- Deploy and wait for the service to build. Render will provide an `https://...onrender.com` URL.

4) Post-deploy checks
- Open `/` and `/login` to verify UI and auth flows.
- Test vehicle creation and ensure persistence works.
- Check logs in Render's dashboard for errors and adjust settings.

5) Optional (custom domain + HTTPS)
- Add a custom domain in Render and follow the DNS instructions.
- Render will provision TLS automatically.

If you'd like, I can:
- Add environment-aware cookie settings to `app.py` (set Secure and SameSite based on `ENV` or `SESSION_COOKIE_SECURE` env var).
- Add a small `health` endpoint and readiness probe.
- Convert JSON persistence to Postgres with a simple migration.

Tell me which of the optional items to implement next and I'll apply the changes and run quick local tests.
