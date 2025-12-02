import redis
import logging

class RedisLogHandler(logging.Handler):
    """A logging handler that publishes log records to a Redis channel.

    Attributes:
        redis_client: The Redis client instance.
        job_id: The ID of the job to which the logs belong.
    """
    def __init__(self, job_id, host='redis', port=6379):
        """Initializes the RedisLogHandler.

        Args:
            job_id: The ID of the job.
            host: The Redis host. Defaults to 'redis'.
            port: The Redis port. Defaults to 6379.
        """
        super().__init__()
        self.redis_client = redis.Redis(host=host, port=port, db=0)
        self.job_id = job_id

    def emit(self, record):
        """Formats and publishes a log record to Redis.

        Args:
            record: The log record to emit.
        """
        log_entry = self.format(record)
        self.redis_client.publish(f"job:{self.job_id}:logs", log_entry)

def get_redis_logger(job_id):
    """Creates and configures a logger that sends logs to Redis.

    Args:
        job_id: The ID of the job for which to create the logger.

    Returns:
        A configured logger instance.
    """
    logger = logging.getLogger(f"redis_logger_{job_id}")
    logger.setLevel(logging.INFO)
    handler = RedisLogHandler(job_id)
    formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    if not logger.handlers:
        logger.addHandler(handler)
    return logger
