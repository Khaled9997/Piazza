# Piazza API image
FROM python:3.12.8-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIAZZA_DATABASE_PATH=/data/piazza.db

WORKDIR /app

# Install dependencies first so this layer is cached between code changes
COPY requirements.txt .
RUN pip install -r requirements.txt

# Run as an unprivileged user; /data is where the SQLite file lives and must
# be mounted from a volume (Docker) or PersistentVolumeClaim (Kubernetes).
RUN useradd --uid 1000 --create-home piazza \
    && mkdir -p /data \
    && chown piazza:piazza /data

COPY app ./app

USER piazza
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"

# PIAZZA_JWT_SECRET has no default: it must be supplied at runtime.
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
