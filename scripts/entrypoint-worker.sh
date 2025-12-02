#!/bin/bash
set -e

if [ "${ENABLE_VNC:-true}" = "true" ]; then
    echo "Starting VNC server..."
    Xvfb :99 -screen 0 1920x1080x24 -ac -pn &
    sleep 3
    DISPLAY=:99 fluxbox &
    sleep 1
    DISPLAY=:99 x11vnc -display :99 -forever -nopw &
    sleep 1
    echo "VNC ready on port 5900"
else
    echo "VNC disabled"
fi

export PYTHONPATH=/app
sleep 1

if [ $# -gt 0 ]; then
    exec "$@"
fi

if [ "$USE_REDIS" = "true" ]; then
    echo "Starting Celery worker..."
    # Start Celery worker with new module path
    celery -A src.services.worker.celery_app worker --loglevel=info
else
    echo "Worker ready in sync mode"
    python -c "import time; time.sleep(999999)"
fi
