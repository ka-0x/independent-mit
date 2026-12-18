# Independent MIT — production backend image (gunicorn, non-root, no compilers).
# Build context: project root
# The development image (backend.Dockerfile) is unchanged.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings \
    DJANGO_DEBUG=false

WORKDIR /app

COPY backend/requirements.txt backend/requirements-production.txt /app/backend/
RUN pip install --no-cache-dir -r /app/backend/requirements-production.txt

COPY backend /app/backend
COPY integrations /app/integrations
COPY academic_data /app/academic_data
COPY infrastructure/docker/healthcheck.py /app/healthcheck.py
RUN chown root:root /app/healthcheck.py && chmod 444 /app/healthcheck.py

# Create the unprivileged runtime user and collect static files at build time.
# The build-time key is only used by collectstatic; it is never present at runtime.
RUN useradd --uid 10001 --home-dir /home/app --create-home --shell /usr/sbin/nologin app \
    && mkdir -p /app/backend/media /app/backend/staticfiles \
    && cd /app/backend \
    && DJANGO_SECRET_KEY=build-time-collectstatic-key-not-used-at-runtime \
       python manage.py collectstatic --noinput --clear \
    && chown -R app:app /app/backend/staticfiles /app/backend/media \
    && chmod -R a-w /app/backend/staticfiles

USER app
WORKDIR /app/backend

# The production settings module (config.settings_production) is selected by
# compose.production.yaml. This image has no shell toolchain for student code
# and no Docker socket; lab execution is disabled by the production settings.
EXPOSE 8001

CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:8001 --workers ${GUNICORN_WORKERS:-2} --threads ${GUNICORN_THREADS:-2} --timeout ${GUNICORN_TIMEOUT:-60} --access-logfile - --error-logfile - --log-level ${GUNICORN_LOG_LEVEL:-info}"]
