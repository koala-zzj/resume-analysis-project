# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OFFLINE=true \
    PORT=8000

# Noto CJK keeps PDF rendering consistent; if apt is unreachable the built-in
# ReportLab CID font is still a usable fallback.
RUN (apt-get update \
    && apt-get install -y --no-install-recommends fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*) || true

WORKDIR /app

COPY pyproject.toml README.md ./
COPY app ./app

# Aliyun ECS can override with:
#   --build-arg PIP_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN pip install --no-cache-dir --index-url "${PIP_INDEX_URL}" .

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/data /app/exports \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '8000') + '/health', timeout=3)"

CMD ["sh", "-c", "python -m app.cli serve --host 0.0.0.0 --port ${PORT:-8000}"]