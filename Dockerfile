# Image de production VoltPlan (Streamlit).
# Build :  docker build -t voltplan .
# Run   :  docker run -d --name voltplan -p 8501:8501 ^
#            -e VOLTPLAN_USERS="admin:pbkdf2_sha256$260000$<sel>$<empreinte>" voltplan
# Les secrets ne sont jamais intégrés à l'image (.dockerignore) : passez-les par variables
# d'environnement (VOLTPLAN_USERS) ou montez .streamlit/secrets.toml en volume.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONIOENCODING=utf-8 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Exécution sans privilèges root.
RUN useradd --create-home --uid 10001 voltplan && chown -R voltplan:voltplan /app
USER voltplan

# Port interne : 8501 par défaut, ou la variable PORT fournie par l'hébergeur (Render, Railway…).
EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/_stcore/health' % os.environ.get('PORT', '8501'), timeout=4)"

CMD ["sh", "-c", "exec streamlit run app.py --server.port=${PORT:-8501} --server.address=0.0.0.0 --server.headless=true"]
