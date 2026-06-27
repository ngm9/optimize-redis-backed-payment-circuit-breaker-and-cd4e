#!/usr/bin/env bash
set -e

echo "Stopping and removing containers, networks, and volumes for task..."
docker-compose -f /root/task/docker-compose.yml down --volumes --remove-orphans || true

echo "Removing specific Docker images related to this task..."
IMAGE_IDS=$(docker images -q | grep -E 'utkrusht-fastapi-redis|redis:7-alpine' || true)
if [ -n "$IMAGE_IDS" ]; then
  docker rmi -f $IMAGE_IDS || true
fi

echo "Running docker system prune to clean dangling resources..."
docker system prune -a --volumes -f || true

echo "Deleting task directory and cached Python files..."
rm -rf /root/task || true

echo "Cleanup completed successfully! Droplet is now clean."
