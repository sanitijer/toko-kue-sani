# Base image Python slim untuk mengurangi ukuran dan komponen yang tidak diperlukan.
# Untuk lingkungan produksi, pin image menggunakan digest setelah proses verifikasi.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DB_PATH=/data/tokokue.db

# Aplikasi dijalankan sebagai user non-root dengan UID/GID tetap.
RUN groupadd --system --gid 10001 appgroup \
 && useradd --system --uid 10001 --gid appgroup --no-create-home \
      --shell /usr/sbin/nologin appuser

WORKDIR /app

# Dependency dipisah agar Docker dapat menggunakan cache layer.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Source code tetap dimiliki root dan hanya dapat dibaca oleh appuser.
COPY app.py database.py ./
COPY templates ./templates
RUN mkdir -p /data \
 && chown appuser:appgroup /data \
 && chmod 750 /data

USER 10001:10001
EXPOSE 5000
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:5000/login', timeout=2)" || exit 1

# Satu worker karena pembatasan percobaan login disimpan di memori proses.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
