# Boxbridge MVP container image (production defaults, non-root).
# Build/run not verified in authoring environment (Docker unavailable locally);
# verify in CI/Render before relying on it. See docs/plan/deployment.md.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    BOXBRIDGE_HOST=0.0.0.0 \
    BOXBRIDGE_PORT=8791 \
    BOXBRIDGE_ENV=production \
    BOXBRIDGE_DEMO=0 \
    BOXBRIDGE_DB=/data/boxbridge.db \
    BOXBRIDGE_UPLOADS=/data/uploads

# libgl1/libglib2.0-0/libgomp1 are runtime libraries for RapidOCR/OpenCV/ONNX Runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin boxbridge

WORKDIR /app
COPY requirements.lock /app/requirements.lock
RUN pip install -r /app/requirements.lock

COPY app/ /app/app/
RUN mkdir -p /data/uploads /app/app/backup && chown -R boxbridge:boxbridge /data /app

USER boxbridge
VOLUME ["/data"]
EXPOSE 8791

CMD ["sh", "-c", "BOXBRIDGE_PORT=${BOXBRIDGE_PORT:-${PORT:-8791}} exec python -X utf8 app/server.py"]
