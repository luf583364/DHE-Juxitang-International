FROM python:3.13.16-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
WORKDIR /app

COPY requirements.lock requirements-production.lock ./
RUN pip install --no-cache-dir -r requirements-production.lock \
    && python -m playwright install --with-deps chromium \
    && apt-get update \
    && apt-get install -y --no-install-recommends fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 oecn \
    && useradd --uid 10001 --gid 10001 --create-home oecn \
    && chmod -R a+rX /opt/browsers

COPY . .
USER 10001:10001
ENTRYPOINT ["python", "tools/production.py", "--config", "/run/oecn/production.json"]
CMD ["serve"]
