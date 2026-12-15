# ── Foresight Traffic — Frontend Dockerfile ───────────────────────────────────
# Service Streamlit uniquement (frontend).
# Build:  docker build -f frontend/Dockerfile -t foresight-frontend .
# Run:    docker run -p 8501:8501 --env-file .env foresight-frontend

FROM python:3.10-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl --fail http://localhost:8501/_stcore/health || exit 1

# Point d'entrée : frontend/app.py (exécuté depuis la racine /app)
CMD ["streamlit", "run", "frontend/app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true"]
