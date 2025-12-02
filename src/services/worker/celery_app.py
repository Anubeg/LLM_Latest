import os
import logging
from celery import Celery

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configure Celery
# In Docker: use REDIS_HOST environment variable (defaults to "redis")
# Locally: use localhost or USE_REDIS=false for synchronous mode

USE_REDIS = os.getenv("USE_REDIS", "false").lower() == "true"

if USE_REDIS:
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = os.getenv("REDIS_PORT", "6379")
    BROKER_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/0"
    logger.info(f"Celery connecting to Redis at {REDIS_HOST}:{REDIS_PORT}")
else:
    BROKER_URL = None
    logger.info("Celery running in synchronous mode (no broker needed)")

celery_app = Celery(
    'worker',
    broker=BROKER_URL if USE_REDIS else None,
    backend=BROKER_URL if USE_REDIS else None,
    include=['src.services.worker.tasks']  # Tell Celery where to find tasks
)

# Configure based on Redis availability
if USE_REDIS:
    celery_app.conf.update(
        task_track_started=True,
    )
else:
    # Synchronous execution for development
    celery_app.conf.update(
        task_always_eager=True,
        task_eager_propagates=True,
        task_track_started=True,
    )
