from fastapi import FastAPI, HTTPException, Depends
import uuid
import redis
import time
import json
import os
import boto3
import logging
import json
import yaml
from botocore.exceptions import NoCredentialsError, ClientError
from .schemas import StartJobPayload, JobStatus # Added JobStatus import
from src.services.worker.tasks import orchestrate_crawl_task # Updated import

app = FastAPI(title="Crawl Service API")
logger = logging.getLogger(__name__)

@app.on_event("startup")

async def startup_event():

    """Initializes the API at startup.



    This function sets up the basic logging configuration for the application.

    """

    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

    logger.info("API starting up...")





# --- Clients and Configuration ---

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")  # Default to localhost for local development

REDIS_PORT = os.getenv("REDIS_PORT", "6379")

try:

    redis_client = redis.Redis(host=REDIS_HOST, port=int(REDIS_PORT), db=0, decode_responses=True, socket_connect_timeout=2)

    redis_client.ping()

    logger.info("Connected to Redis successfully")

except Exception as e:

    logger.error(f"Failed to connect to Redis at {REDIS_HOST}:{REDIS_PORT}: {e}")

    logger.info("Running without Redis - job status tracking disabled")

# CONFIGS_DIR and DEFAULT_CONFIG_PATH/DEFAULT_PROMPT_PATH are no longer needed here



# --- Authentication (Placeholder) ---

def get_current_user():

    """Gets the current user.



    This is a placeholder for a real authentication system (e.g., OAuth2).

    In a real application, this would decode a JWT token and return the user's ID.



    Returns:

        The user ID of the current user.

    """

    return "placeholder_user_123"



# --- Health Check ---

@app.get("/health")

def health_check():

    """Checks the health of the API and its connection to Redis.



    Returns:

        A dictionary with the API status and Redis connection status.

    """

    redis_status = "connected"

    try:

        redis_client.ping()

    except Exception as e:

        redis_status = f"disconnected: {str(e)}"

    

    return {

        "status": "ok",

        "redis": redis_status

    }



# --- API Endpoints ---

@app.post("/jobs/start", response_model=JobStatus, status_code=202)

def start_crawl_job(payload: StartJobPayload, user_id: str = Depends(get_current_user)):

    """Starts a new crawl job.



    This endpoint receives the job parameters, creates a unique job ID,

    stores the job information in Redis, and dispatches the job to a Celery worker.



    Args:

        payload: The payload containing the job parameters.

        user_id: The ID of the user starting the job.



    Returns:

        A JobStatus object with the job ID and initial status.

    """

    start_time = time.time()

    job_id = str(uuid.uuid4())

    logger.info(f"Starting job {job_id} for user {user_id}")

    

    # The developer_config, prompt, and new crawl parameters are now received directly from the payload.

    final_developer_config = payload.developer_config

    final_prompt_text = payload.prompt



    try:

        redis_client.hset(

            f"job:{job_id}",

            mapping={

                "status": "PENDING",

                "developer_config": yaml.dump(final_developer_config),

                "prompt": final_prompt_text,

                "user_id": user_id,

                "brand_name": payload.brand_name,

                "category_name": payload.category_name,

                "start_url": payload.start_url,

                "depth": payload.depth,

            }

        )

    except Exception as e:

        logger.warning(f"Redis not available: {e}. Continuing without job tracking...")



    try:

        # Try to dispatch to Celery worker

        orchestrate_crawl_task.delay(

            job_id,

            payload.brand_name,

            payload.category_name,

            payload.start_url,

            payload.depth,

            final_developer_config,

            final_prompt_text,

        )

        logger.info(f"Job {job_id} dispatched to Celery worker")

    except Exception as e:

        logger.error(f"Failed to dispatch job {job_id} to Celery: {e}")

        logger.info("Celery worker not available. To run jobs, start Celery worker: celery -A app.worker.celery_app worker")

        # Return PENDING status anyway - client can poll for updates

    

    return JobStatus(job_id=job_id, status="PENDING")



@app.get("/jobs/status/{job_id}", response_model=JobStatus)

def get_job_status(job_id: str):

    """Gets the status of a crawl job.



    Args:

        job_id: The ID of the job to get the status for.



    Returns:

        A JobStatus object with the current status of the job.



    Raises:

        HTTPException: If the job is not found or Redis is unavailable.

    """

    try:

        job_data = redis_client.hgetall(f"job:{job_id}")

    except Exception as e:

        logger.error(f"Failed to get job status from Redis: {e}")

        raise HTTPException(status_code=503, detail="Redis unavailable")

    

    if not job_data:

        logger.error(f"Job not found: {job_id}")

        raise HTTPException(status_code=404, detail="Job not found")

    

    status = job_data.get("status", "UNKNOWN")

    total_sub_urls = int(job_data.get("total_sub_urls", 0))

    

    completed_sub_urls_raw = redis_client.lrange(f"job:{job_id}:completed_sub_urls", 0, -1)

    failed_sub_urls_raw = redis_client.lrange(f"job:{job_id}:failed_sub_urls", 0, -1)



    completed_sub_urls = [json.loads(item) for item in completed_sub_urls_raw]

    failed_sub_urls = [json.loads(item) for item in failed_sub_urls_raw]



    all_results_paths = []

    all_s3_keys = []



    for sub_url_result in completed_sub_urls:

        if "results_paths" in sub_url_result:

            all_results_paths.extend(sub_url_result["results_paths"])

        if "s3_keys" in sub_url_result:

            all_s3_keys.extend(sub_url_result["s3_keys"])



    # Determine overall status based on sub-tasks

    if status == "RUNNING: Sub-tasks dispatched. Waiting for completion...":

        if total_sub_urls > 0:

            processed_count = len(completed_sub_urls) + len(failed_sub_urls)

            if processed_count == total_sub_urls:

                if len(failed_sub_urls) == 0:

                    status = "COMPLETED"

                else:

                    status = "COMPLETED_WITH_ERRORS"

            else:

                status = f"RUNNING: {processed_count}/{total_sub_urls} sub-tasks processed"

        else:

            status = "RUNNING: No sub-tasks to process"

    elif status == "COMPLETED_NO_DATA" and total_sub_urls > 0:

        # If orchestrator found sub-urls but none completed successfully

        if len(completed_sub_urls) == 0 and len(failed_sub_urls) == total_sub_urls:

            status = "COMPLETED_WITH_ERRORS"

        elif len(completed_sub_urls) > 0:

            status = "COMPLETED" # Override if sub-tasks actually produced data

    # Get logs from Redis
    logs = job_data.get("logs", "")
    
    # Load extracted data from result files using job-specific Redis list
    extracted_data = []
    try:
        # Get results paths ONLY from this job's Redis list (for proper job isolation)
        # Do NOT use all_results_paths as it may contain paths from other jobs
        results_paths = []
            
        # Fetch incremental results from job-specific Redis list
        try:
            incremental_results = redis_client.lrange(f"job:{job_id}:results_list", 0, -1)
            if incremental_results:
                results_paths = list(incremental_results)  # Convert bytes to list
                # Deduplicate preserving order
                seen = set()
                results_paths = [x for x in results_paths if not (x in seen or seen.add(x))]
                logger.info(f"Loaded {len(results_paths)} file paths from Redis for job {job_id}")
        except Exception as e:
            logger.warning(f"Failed to fetch incremental results for job {job_id}: {e}")
    
        # Filter for extracted JSON files and load them
        extracted_file_count = 0
        for path in results_paths:
            if path.endswith("_extracted.json"):
                try:
                    # Path is absolute within the container (/app/data/results/...)
                    if os.path.exists(path):
                        with open(path, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                            # Handle both single object and array formats
                            if isinstance(data, list):
                                extracted_data.extend(data)
                            else:
                                extracted_data.append(data)
                            extracted_file_count += 1
                except Exception as e:
                    logger.warning(f"Failed to load extracted data from {path}: {e}")
                    continue
        
        logger.info(f"Loaded {len(extracted_data)} items from {extracted_file_count} extracted files for job {job_id}")
    except Exception as e:
        logger.error(f"Error aggregating extracted data: {e}")
        extracted_data = []
    
    # Get performance metrics
    duration_seconds = job_data.get("duration_seconds")
    cpu_usage = job_data.get("cpu_usage_percent")
    memory_used_gb = job_data.get("memory_used_gb")
    memory_percent = job_data.get("memory_percent")

    return JobStatus(
        job_id=job_id,
        status=status,
        results_paths=all_results_paths,
        s3_keys=all_s3_keys,
        logs=logs,
        extracted_data=extracted_data,
        duration_seconds=int(duration_seconds) if duration_seconds else None,
        cpu_usage_percent=float(cpu_usage) if cpu_usage else None,
        memory_used_gb=float(memory_used_gb) if memory_used_gb else None,
        memory_percent=float(memory_percent) if memory_percent else None,
    )



@app.post("/jobs/{job_id}/cancel", response_model=dict)

def cancel_job(job_id: str, user_id: str = Depends(get_current_user)):

    """Cancels a running crawl job.

    

    Args:

        job_id: The ID of the job to cancel.

        user_id: The ID of the user requesting the cancellation.

    

    Returns:

        A dictionary with the cancellation status.

    

    Raises:

        HTTPException: If the job is not found or user is not authorized.

    """

    try:

        job_data = redis_client.hgetall(f"job:{job_id}")

    except Exception as e:

        logger.error(f"Failed to get job from Redis: {e}")

        raise HTTPException(status_code=503, detail="Redis unavailable")

    

    if not job_data:

        raise HTTPException(status_code=404, detail="Job not found")

    

    # Check authorization

    if job_data.get('user_id') != user_id:

        raise HTTPException(status_code=403, detail="Not authorized to cancel this job")

    

    # Check if job can be cancelled

    current_status = job_data.get("status", "UNKNOWN")

    if current_status in ["COMPLETED", "FAILED", "CANCELLED", "COMPLETED_NO_DATA", "COMPLETED_WITH_ERRORS"]:

        return {"message": f"Job already finished with status: {current_status}", "success": False}

    

    # Update status to CANCELLED

    try:

        redis_client.hset(f"job:{job_id}", "status", "CANCELLED")

        logger.info(f"Job {job_id} cancelled by user {user_id}")

        return {"message": "Job cancellation requested", "success": True, "job_id": job_id}

    except Exception as e:

        logger.error(f"Failed to cancel job {job_id}: {e}")

        raise HTTPException(status_code=500, detail="Failed to cancel job")



@app.get("/jobs/{job_id}/download-local", response_model=dict)

def download_local_result(job_id: str, user_id: str = Depends(get_current_user)):

    """Gets a list of local paths for the result files of a job.



    This endpoint is intended for local testing and provides direct file paths

    on the server.



    Args:

        job_id: The ID of the job.

        user_id: The ID of the user requesting the download.



    Returns:

        A dictionary containing a list of local file paths.



    Raises:

        HTTPException: If the job is not found, not complete, or the user is

            not authorized.

    """

    job_data = redis_client.hgetall(f"job:{job_id}")



    # 1. Authentication is handled by Depends(get_current_user)

    # 2. Authorization (Ownership Check)

    if not job_data or job_data.get('user_id') != user_id:

        raise HTTPException(status_code=404, detail="Job not found or access denied.")



    # 3. Status Check

    status = job_data.get("status", "UNKNOWN")

    if not status.startswith("COMPLETED"): # Check for "COMPLETED" or "COMPLETED_WITH_ERRORS"

        raise HTTPException(status_code=400, detail=f"Job is not complete. Status: {status}")



    # Aggregate local paths from all completed sub-tasks

    completed_sub_urls_raw = redis_client.lrange(f"job:{job_id}:completed_sub_urls", 0, -1)

    all_results_paths = []

    for item in completed_sub_urls_raw:

        sub_url_result = json.loads(item)

        if "results_paths" in sub_url_result:

            all_results_paths.extend(sub_url_result["results_paths"])



    if not all_results_paths:

        raise HTTPException(status_code=404, detail="No local result files found for this job.")

    

    # Verify all paths exist before returning

    for path in all_results_paths:

        if not os.path.exists(path):

            raise HTTPException(status_code=404, detail=f"Result file not found on server: {path}")



    return {"results_paths": all_results_paths}



@app.get("/jobs/{job_id}/download-url", response_model=dict)

def get_s3_download_url(job_id: str, user_id: str = Depends(get_current_user)):

    """Generates pre-signed S3 URLs for the result files of a job.



    This endpoint is intended for production use and provides secure, temporary

    URLs to download files from S3.



    Args:

        job_id: The ID of the job.

        user_id: The ID of the user requesting the download.



    Returns:

        A dictionary containing a list of pre-signed S3 download URLs.



    Raises:

        HTTPException: If the job is not found, not complete, the user is not

            authorized, or S3 is not configured.

    """

    job_data = redis_client.hgetall(f"job:{job_id}")



    # 1. Authentication is handled by Depends(get_current_user)

    # 2. Authorization (Ownership Check)

    if not job_data or job_data.get('user_id') != user_id:

        raise HTTPException(status_code=404, detail="Job not found or access denied.")



    # 3. Status Check

    # We need to check if the overall job is completed, not just if sub-tasks are done

    status = job_data.get("status", "UNKNOWN")

    if not status.startswith("COMPLETED"): # Check for "COMPLETED" or "COMPLETED_WITH_ERRORS"

        raise HTTPException(status_code=400, detail=f"Job is not complete. Status: {status}")



    # Retrieve the developer config stored in Redis during job creation

    developer_config_str = job_data.get("developer_config")

    if not developer_config_str:

        raise HTTPException(status_code=404, detail="Developer config not found in job data.")



    try:

        developer_config = yaml.safe_load(developer_config_str)

    except yaml.YAMLError:

        raise HTTPException(status_code=500, detail="Failed to parse developer config from job data.")



    s3_bucket = developer_config.get("system", {}).get("s3_bucket_name")



    if not s3_bucket:

        raise HTTPException(status_code=404, detail="S3 not configured for this brand.")



    # Aggregate S3 keys from all completed sub-tasks

    completed_sub_urls_raw = redis_client.lrange(f"job:{job_id}:completed_sub_urls", 0, -1)

    all_s3_keys = []

    for item in completed_sub_urls_raw:

        sub_url_result = json.loads(item)

        if "s3_keys" in sub_url_result:

            all_s3_keys.extend(sub_url_result["s3_keys"])



    if not all_s3_keys:

        raise HTTPException(status_code=404, detail="No S3 files found for this job.")



    download_urls = []



    try:

        s3_client = boto3.client("s3")

        for key in all_s3_keys:

            url = s3_client.generate_presigned_url(

                'get_object',

                Params={'Bucket': s3_bucket, 'Key': key},

                ExpiresIn=3600  # URL expires in 1 hour

            )

            download_urls.append(url)

        return {"download_urls": download_urls}

    except (NoCredentialsError):

        raise HTTPException(status_code=500, detail="Server is not configured for AWS access.")

    except ClientError:

        logger.exception("Boto3 client error")

        raise HTTPException(status_code=500, detail="Could not generate download URLs.")
