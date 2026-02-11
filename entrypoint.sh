#!/bin/bash
set -e

# Wait for PostgreSQL to be ready
echo "Waiting for PostgreSQL..."
while ! python -c "import psycopg2; psycopg2.connect(dbname='${DATABASE_NAME}', user='${DATABASE_USER}', password='${DATABASE_PASSWORD}', host='${DATABASE_HOST}')" 2>/dev/null; do
    sleep 1
done
echo "PostgreSQL is ready!"

if [ "$1" = "web" ]; then
    echo "Running migrations..."
    python manage.py migrate --noinput

    echo "Triggering data ingestion..."
    python manage.py trigger_ingestion

    echo "Starting Django development server..."
    python manage.py runserver 0.0.0.0:8000

elif [ "$1" = "celery" ]; then
    echo "Starting Celery worker..."
    celery -A credit_approval worker --loglevel=info

else
    exec "$@"
fi
