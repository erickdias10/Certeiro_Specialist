# syntax=docker/dockerfile:1
#
# Certeiro · DIAS — Dados · IA · Segurança — Erick Dias Pessoa
#
# Imagem única (template oficial DIAS): frontend estático + API FastAPI.
# Porta: ${PORT} (Render injeta 10000; App Runner/local usam 8080).
#
# Build de entrega:
#   docker build --target runtime -t certeiro .
# Execução local (com banco opcional):
#   docker run --rm -p 8080:8080 -e SYNC_SECRET="frase-longa-de-teste" -e DATABASE_URL="postgresql://..." certeiro

FROM python:3.12-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="certeiro" \
      org.opencontainers.image.description="Certeiro — preparatório SCS-C03 (DIAS · Dados · IA · Segurança)" \
      org.opencontainers.image.vendor="DIAS" \
      org.opencontainers.image.authors="Erick Dias Pessoa <ds.erickdias@gmail.com>"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8080

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/ /app/backend/
COPY index.html sw.js manifest.webmanifest /app/frontend/
COPY assets/ /app/frontend/assets/
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh

RUN adduser --disabled-password --gecos "" --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER 10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8080') + '/health', timeout=3)"]

CMD ["/app/docker-entrypoint.sh"]

# Último estágio = desenvolvimento local (docker compose build sem target).
# No Render, o render.yaml define dockerCommand para usar o entrypoint de produção.
FROM runtime AS development

USER root
RUN pip install --no-cache-dir watchfiles==0.24.0
USER 10001

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8080", "--reload"]
