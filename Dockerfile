# Boxbridge MVP container image.
# NOTE: written for Python 3.12 slim + local OCR; not built in the authoring
# environment (Docker unavailable there). See docs/plan/deployment.md.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    BOXBRIDGE_HOST=0.0.0.0 \
    BOXBRIDGE_PORT=8791 \
    BOXBRIDGE_DB=/data/boxbridge.db \
    BOXBRIDGE_UPLOADS=/data/uploads \
    BOXBRIDGE_DEMO=1

# libgl1/libglib2.0-0/libgomp1 are runtime libraries for RapidOCR/OpenCV/ONNX Runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install pymupdf "rapidocr-onnxruntime==1.2.3"

WORKDIR /app
COPY app/ /app/app/

RUN mkdir -p /data/uploads
VOLUME ["/data"]
EXPOSE 8791

CMD ["python", "-X", "utf8", "app/server.py"]
