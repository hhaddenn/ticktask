FROM python:3.12-slim

# No .pyc files in the image, and logs reach `docker logs` straight away
# instead of sitting in Python's output buffer.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies before the code: this layer is only rebuilt when
# requirements.txt changes, not on every code change.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# settings.py requires these to load, but collectstatic never uses them.
# Placeholders, not secrets: they exist only for this command, and the real
# values come from the environment at runtime (without them Django won't start).
RUN SECRET_KEY=build-only-placeholder DATABASE_URL=sqlite://:memory: python manage.py collectstatic --noinput

# Run as an unprivileged user. The code was copied as root, so the app
# can read it but not modify it if it is ever compromised.
RUN useradd --system --no-create-home app
USER app

EXPOSE 8000
CMD ["gunicorn", "config.wsgi", "--bind", "0.0.0.0:8000", "--workers", "2"]

