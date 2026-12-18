# Independent MIT — backend image (Django API)
# Build context: project root
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# gcc/g++ are used by the local C/C++ lab fallback (the sandbox runs code on the host side
# only when configured). Keep the image small: no build-essential unless needed.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl gcc g++ libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install -r /app/backend/requirements.txt

COPY backend /app/backend
COPY integrations /app/integrations
COPY academic_data /app/academic_data

WORKDIR /app/backend

# NOTE: Django's development server is used here for a simple, dependable local stack.
# For a public deployment, run a production WSGI server (for example gunicorn) behind
# an HTTPS reverse proxy. See docs/DEPLOYMENT_ARCHITECTURE.md.
EXPOSE 8001

CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py collectstatic --noinput >/dev/null && python manage.py runserver 0.0.0.0:8001 --noreload"]
