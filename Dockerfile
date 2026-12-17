FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AZULENDAR_DB_PATH=/app/data/azulendar_lite.db

WORKDIR /app

RUN groupadd --gid 10001 azulendar \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin azulendar

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY db.py server.py /app/
COPY web /app/web

RUN mkdir -p /app/data && chown -R azulendar:azulendar /app

USER azulendar

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
