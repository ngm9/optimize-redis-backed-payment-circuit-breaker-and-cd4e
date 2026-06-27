#!/usr/bin/env bash
set -e

BASE_DIR=/root/task
cd "$BASE_DIR"

echo "Starting Docker containers..."
docker-compose -f "$BASE_DIR/docker-compose.yml" up -d

echo "Waiting for Redis to be ready..."
for i in {1..30}; do
  if docker exec utkrusht_redis redis-cli ping >/dev/null 2>&1; then
    echo "Redis is ready."
    break
  fi
  echo "Redis not ready yet, retrying... ($i)"
  sleep 2
done

echo "Waiting for FastAPI application to be ready..."
for i in {1..30}; do
  if curl -sS http://localhost:8000/api/health >/dev/null 2>&1; then
    echo "FastAPI application is responding."
    break
  fi
  echo "FastAPI not ready yet, retrying... ($i)"
  sleep 2
done

echo "Verifying FastAPI can talk to Redis via health endpoint..."
curl -sS http://localhost:8000/api/health || true

echo "Environment setup complete. Application and Redis are running."
