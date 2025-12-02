"""
Helper functions for job status determination.

This module provides utility functions to check job status states
in a consistent way across the frontend.
"""


def is_job_running(status: str) -> bool:
    """Determines if a job is currently running based on its status string.
    
    A job is considered running if its status starts with "RUNNING:" or is "PENDING".
    This handles cases where the API modifies status strings to include progress info,
    like "RUNNING: 3/5 sub-tasks processed".
    
    Args:
        status: The job status string from the API
        
    Returns:
        True if the job is currently running, False otherwise
    """
    if not status:
        return False
    
    # Job is running if status starts with these prefixes
    running_prefixes = ["RUNNING:", "RUNNING", "PENDING"]
    
    for prefix in running_prefixes:
        if status.startswith(prefix):
            return True
    
    return False


def is_job_terminal(status: str) -> bool:
    """Determines if a job has reached a terminal (final) state.
    
    A job is terminal if it has completed, failed, or been cancelled.
    Terminal statuses may have additional info appended, so we check prefixes.
    
    Args:
        status: The job status string from the API
        
    Returns:
        True if the job is in a terminal state, False otherwise
    """
    if not status:
        return False
    
    # Terminal status prefixes (job is done)
    terminal_prefixes = [
        "COMPLETED",
        "FAILED",
        "CANCELLED",
    ]
    
    for prefix in terminal_prefixes:
        if status.startswith(prefix):
            return True
    
    return False


def should_poll_job_status(status: str, final_fetch_done: bool = False) -> bool:
    """Determines if we should continue polling the job status.
    
    We should poll if:
    1. The job is currently running, OR
    2. The job just completed and we haven't done a final fetch yet
    
    Args:
        status: The job status string from the API
        final_fetch_done: Whether we've already done a final status fetch after completion
        
    Returns:
        True if we should poll, False if we should stop
    """
    # Always poll if job is running
    if is_job_running(status):
        return True
    
    # If job is terminal and we haven't done final fetch, poll once more
    if is_job_terminal(status) and not final_fetch_done:
        return True
    
    # Otherwise, stop polling
    return False
