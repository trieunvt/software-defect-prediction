FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SDP_RUNTIME_DIR=/var/lib/modulescope/runtime \
    SDP_MODEL_DIR=/var/lib/modulescope/models
WORKDIR /app
COPY requirements.txt requirements-reproduction.txt ./
RUN pip install --no-cache-dir -r requirements.txt -c requirements-reproduction.txt \
    && useradd --uid 10001 --create-home service \
    && mkdir -p /var/lib/modulescope/runtime /var/lib/modulescope/models \
    && chown -R service:service /var/lib/modulescope
COPY app/ app/
COPY static/ static/
COPY data/downloads/jm1.csv data/downloads/jm1.csv
USER service
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/ready', timeout=4)"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers"]
