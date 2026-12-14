# Optional Docker image for hosts that need the Tesseract OCR binary.
#
# Build from the repository root so the root-level `ai/` package is included:
#   docker build -f backend/Dockerfile -t schemewise-api .
#
# This image has not been built or run in the development environment because
# Docker is unavailable there. Validate it in the hosting pipeline before
# relying on scanned-page OCR in production.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# tesseract-ocr provides the OCR binary; libgomp1 is required by torch, which
# sentence-transformers pulls in for local embeddings.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-eng \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY backend/ ./backend
COPY ai/ ./ai

# app/__init__.py resolves the repository root as /app, where `ai/` lives.
WORKDIR /app/backend

EXPOSE 8000

# Render supplies $PORT. The shell form is needed to expand it at runtime.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
