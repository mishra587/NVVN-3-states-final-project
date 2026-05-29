#!/bin/sh
set -e

echo "Starting NVVN Web Application..."

# Wait for postgres
echo "Waiting for postgres..."
while ! nc -z db 5432; do
  sleep 1
done
echo "Postgres is ready"

# Wait for redis
echo "Waiting for redis..."
while ! nc -z redis 6379; do
  sleep 1
done
echo "Redis is ready"

echo "All services ready"

# Run migrate
echo "Running migrate..."
python manage.py migrate --noinput
echo "Migrate complete"

# Create super admin
echo "Creating super admin..."
python manage.py create_super_admin || true
echo "Super admin created"

# Seed states (safe if idempotent)
echo "Seeding states data..."
python manage.py seed_states || true
echo "States seeding complete"

# Calculate workers
WORKERS=$(python -c "import multiprocessing; print(multiprocessing.cpu_count() * 2 + 1)")
echo "Starting Gunicorn with $WORKERS workers..."

exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers $WORKERS \
    --reload \
    --timeout 1200 \
    --graceful-timeout 300 \
    --keep-alive 5 \
    --max-requests 1000 \
    --max-requests-jitter 100 \
    --worker-class sync \
    --worker-connections 1000 \
    --log-level info \
    --access-logfile - \
    --error-logfile - \
    --capture-output