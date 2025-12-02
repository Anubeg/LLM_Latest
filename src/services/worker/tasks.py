import os
import redis
import asyncio
import json
import logging

# Handle imports for both local and Docker execution
try:
    from src.services.worker.celery_app import celery_app
    from src.core.crawling import run_crawl
    from src.utils.redis_logger import get_redis_logger
    from src.utils.utils import URLUtils
except ImportError:
    # When running inside Docker container
    try:
        from src.services.worker.celery_app import celery_app
        from src.core.crawling import run_crawl
        from src.utils.redis_logger import get_redis_logger
        from src.utils.utils import URLUtils
    except ImportError as e:
        print(f"Warning: Could not import Celery app or crawling modules: {e}")
        raise

import requests
import boto3
from botocore.exceptions import NoCredentialsError, PartialCredentialsError
from typing import Dict, Any

BATCH_SIZE = 10 # Define batch size for sub-URLs

# The path for results inside the container (will be loaded per task)
# Initialize Redis client. This is a global client for the worker.
# It's safe to use here because the worker process will have one client.
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = os.getenv("REDIS_PORT", "6379")
redis_client = redis.Redis(host=REDIS_HOST, port=int(REDIS_PORT), db=0, decode_responses=True)

def upload_to_s3_if_configured(local_path: str, s3_key: str, job_id: str, s3_bucket: str, logger: logging.Logger):
    """Uploads a file to S3 if the bucket name is configured.

    Args:
        local_path: The local path of the file to upload.
        s3_key: The key (path) to use for the file in the S3 bucket.
        job_id: The ID of the job, for logging purposes.
        s3_bucket: The name of the S3 bucket.
        logger: The logger instance.

    Returns:
        True if the upload was successful, False otherwise.
    """
    if not s3_bucket:
        logger.info(f"Job {job_id}: S3_BUCKET_NAME not set. Skipping S3 upload.")
        return False

    s3_client = boto3.client("s3")
    try:
        s3_client.upload_file(local_path, s3_bucket, s3_key)
        logger.info(f"Job {job_id}: Successfully uploaded {local_path} to s3://{s3_bucket}/{s3_key}")
        return True
    except (NoCredentialsError, PartialCredentialsError):
        logger.error(f"Job {job_id}: ERROR: AWS credentials not configured. Skipping S3 upload.")
    except Exception:
        logger.exception(f"Job {job_id}: ERROR: S3 upload failed")
    return False



@celery_app.task(
    name='worker.tasks.orchestrate_crawl_task',
    autoretry_for=(requests.exceptions.RequestException,),
    retry_backoff=True,
    retry_jitter=True,
    task_time_limit=int(os.getenv("CELERY_TASK_TIME_LIMIT", "3600"))
)

def orchestrate_crawl_task(

    job_id: str,

    brand_name: str,

    category_name: str,

    start_url: str,

    depth: int,

    developer_config: Dict[str, Any],

    prompt: str,

):
    """Celery task to orchestrate a multi-level crawl.

    This task is responsible for setting up the crawl environment, running the
    crawl, collecting the results, and updating the job status in Redis.

    Args:
        job_id: The unique ID for the job.
        brand_name: The name of the brand being crawled.
        category_name: The name of the category being crawled.
        start_url: The URL to start crawling from.
        depth: The maximum depth to crawl.
        developer_config: The developer configuration dictionary.
        prompt: The prompt to use for LLM extraction.
    """
    logger = get_redis_logger(job_id) # Create a job-specific logger

    async def _orchestrate_crawl_task():
        """The async inner function that performs the crawl orchestration."""
        job_key = f"job:{job_id}"
        
        # Import psutil for resource monitoring
        import psutil
        import time as time_module
        
        # Record start time
        start_time = time_module.time()

        try:
            job_data = redis_client.hgetall(job_key)
            if not job_data:
                raise ValueError("Job data not found in Redis")

            if not start_url:
                raise ValueError("START_URL not provided for orchestration.")
            
            # Store start time in Redis
            redis_client.hset(job_key, "start_time", str(start_time))
            redis_client.hset(job_key, "status", "RUNNING: Preparing crawl job...")

            # Define cancellation check function
            async def check_cancellation():
                """Checks if the job has been cancelled in Redis."""
                try:
                    current_status = redis_client.hget(job_key, "status")
                    if current_status == "CANCELLED":
                        return True
                    return False
                except Exception:
                    return False

            # Define progress callback function
            async def progress_callback(message, type="info"):
                """Updates the job status/logs in Redis."""
                try:
                    # Handle result updates specially
                    if type == "result":
                        # message is the file path
                        redis_client.rpush(f"{job_key}:results_list", message)
                        return

                    # Append to logs
                    current_logs_val = redis_client.hget(job_key, "logs")
                    
                    if isinstance(current_logs_val, bytes):
                        current_logs = current_logs_val.decode("utf-8")
                    elif isinstance(current_logs_val, str):
                        current_logs = current_logs_val
                    else:
                        current_logs = ""
                    
                    timestamp = asyncio.get_event_loop().time()
                    new_log = f"[{type.upper()}] {message}\n"
                    redis_client.hset(job_key, "logs", current_logs + new_log)
                    
                    # Update status for important messages (excluding results)
                    if type != "info" and type != "result":
                        redis_client.hset(job_key, "status", f"RUNNING: {message}")
                except Exception as e:
                    # Fallback logging if Redis fails
                    logger.error(f"Failed to update logs in Redis: {e}")

            # 1. Construct final crawler config
            final_developer_config = developer_config.copy()
            if "crawler" not in final_developer_config:
                final_developer_config["crawler"] = {}
            final_developer_config["crawler"]["prompt"] = prompt

            # 2. Define output folder (fixed to "results")
            # Use category_name if available, otherwise job_id
            folder_name = category_name if category_name else job_id
            # Sanitize folder name
            folder_name = URLUtils.sanitize_filename(folder_name)

            output_folder = os.path.join(developer_config["system"]["results_dir"], folder_name)

            os.makedirs(output_folder, exist_ok=True)
            logger.info(f"Job {job_id}: Crawl output will be saved to: {output_folder}")

            redis_client.hset(job_key, "status", f"RUNNING: Starting crawl from {start_url} with depth {depth}...")

            # 3. Execute crawl by calling run_crawl
            async for status in run_crawl(
                developer_config=final_developer_config,
                start_url=start_url,
                output_folder=output_folder,
                max_depth=depth,
                extract_llm=True,
                save_excel=True,
                cancellation_check_func=check_cancellation,
                progress_callback=progress_callback
            ):
                logger.info(f"Job {job_id}: Crawl status: {status}")
                # Status updates are now handled by progress_callback, but we keep this for legacy yield support
                if "message" in status:
                     redis_client.hset(job_key, "status", f"RUNNING: {status['message']}")

            # Check if cancelled after crawl returns
            if await check_cancellation():
                logger.info(f"Job {job_id}: Crawl was cancelled.")
                return "Job cancelled by user."

            # 4. Collect results
            results_paths = []
            s3_keys = []
            s3_bucket = developer_config["system"].get("s3_bucket_name")

            for root, _, files in os.walk(output_folder):
                for file in files:
                    if file.endswith((".csv", ".json", ".md")):
                        local_path = os.path.join(root, file)
                        results_paths.append(local_path)
                        if s3_bucket:
                            s3_key = os.path.relpath(local_path, developer_config["system"]["results_dir"]).replace("\\", "/")
                            if upload_to_s3_if_configured(local_path, s3_key, job_id, s3_bucket, logger):
                                s3_keys.append(s3_key)
            
            # Calculate and store job metrics
            end_time = time_module.time()
            duration = end_time - start_time
            
            # Get current system resource usage
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            
            # Store metrics in Redis
            redis_client.hset(job_key, "end_time", str(end_time))
            redis_client.hset(job_key, "duration_seconds", str(int(duration)))
            redis_client.hset(job_key, "cpu_usage_percent", str(cpu_percent))
            redis_client.hset(job_key, "memory_used_gb", str(round((memory.total - memory.available) / (1024**3), 2)))
            redis_client.hset(job_key, "memory_percent", str(memory.percent))
            
            if not results_paths:
                logger.warning(f"Job {job_id}: No result files found in {output_folder}.")
                redis_client.hset(job_key, "status", "COMPLETED_NO_DATA")
            else:
                redis_client.hset(job_key, "status", "COMPLETED")
                redis_client.hset(job_key, "results_paths", json.dumps(results_paths))
                redis_client.hset(job_key, "s3_keys", json.dumps(s3_keys))

            logger.info(f"Job {job_id}: Completed in {int(duration)}s. CPU: {cpu_percent}%, Memory: {memory.percent}%")
            return f"Job {job_id}: Crawl complete. Found {len(results_paths)} result files."

        except Exception:
            logger.exception(f"Job {job_id}: FAILED - An error occurred during orchestration")
            redis_client.hset(job_key, "status", "FAILED")
            raise

        finally:
            pass # No temp files to clean up anymore
    
    return asyncio.run(_orchestrate_crawl_task())
