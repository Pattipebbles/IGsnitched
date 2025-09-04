#!/bin/bash
set -e

echo "Loading environment variables..."
if [ -f .env ]; then
    export $(cat .env | xargs)
fi

echo "Running Alembic migrations..."
alembic upgrade head

echo "Starting IGsnitched API server..."
uvicorn app.main:app --host 0.0.0.0 --port 5000 --reload