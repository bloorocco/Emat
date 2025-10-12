FROM python:3.11-slim
WORKDIR /app
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Allow the container runtime to set PORT (platforms like Render/Fly/Railway set $PORT)
ENV PORT=8788
EXPOSE 8788
# Use shell form so the $PORT env var is expanded at runtime. Default to 8788 if not provided.
CMD sh -c "uvicorn app:app --host 0.0.0.0 --port ${PORT:-8788}"
