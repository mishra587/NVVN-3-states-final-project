#!/bin/sh
set -e

echo "Waiting for postgres..."
while ! nc -z db 5432; do
  sleep 1
done

echo "Waiting for redis..."
while ! nc -z redis 6379; do
  sleep 1
done

echo "Services ready"

# ✅ IMPORTANT: Run migrations for celery beat tables
echo "Running celery beat migrations..."
python manage.py makemigrations --noinput
python manage.py migrate django_celery_beat --noinput

# Execute the command passed to docker
exec "$@"