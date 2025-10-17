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
