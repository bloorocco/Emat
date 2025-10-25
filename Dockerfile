## Multi-stage Dockerfile for production
FROM python:3.11-slim AS builder
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /app

# System deps (add any OS-level libs needed by your packages)
RUN apt-get update && apt-get install -y --no-install-recommends build-essential gcc libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --upgrade pip
RUN pip wheel --no-deps --wheel-dir /wheels -r requirements.txt

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN addgroup --system app && adduser --system --ingroup app app
WORKDIR /app

COPY --from=builder /wheels /wheels
COPY requirements.txt ./
RUN pip install --no-index --find-links /wheels -r requirements.txt

COPY . /app
RUN chown -R app:app /app

USER app
EXPOSE 8000
ENV PORT=8000
# Use shell form to allow ${PORT} expansion at runtime. If the environment provides PORT, it will be used; otherwise defaults to 8000.
CMD sh -c "gunicorn -k uvicorn.workers.UvicornWorker app:app --bind 0.0.0.0:${PORT:-8000} --workers 3 --timeout 120 --log-file -"
FROM python:3.11-slim
WORKDIR /app
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Allow the container runtime to set PORT (platforms like Render/Fly/Railway set $PORT)
ENV PORT=8000
EXPOSE 8000
# Run with Gunicorn using Uvicorn worker class for concurrency
CMD ["gunicorn", "-k", "uvicorn.workers.UvicornWorker", "app:app", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "120"]
