"""
Job Status Auto-Refresh Fragment

This module contains the fragment function for auto-refreshing job status
without causing circular imports with app.py.
"""
import streamlit as st
import logging
import requests
from src.services.frontend.config import API_URL
from src.services.frontend.status_helpers import should_poll_job_status

logger = logging.getLogger(__name__)


def fetch_job_status(job_idx):
    """Fetches the latest status for a job from the API and updates session state.
    
    Args:
        job_idx: Index of the job in st.session_state.jobs
    """
    job = st.session_state.jobs[job_idx]
    job_id = job.get("job_id")
    
    if not job_id:
        return
    
    try:
        response = requests.get(f"{API_URL}/jobs/status/{job_id}", timeout=5)
        if response.status_code == 200:
            data = response.json()
            # Update job data in session state
            job["status"] = data.get("status", "UNKNOWN")
            job["logs"] = data.get("logs", "")
            job["extracted_data"] = data.get("extracted_data", [])
            # Store performance metrics
            job["duration_seconds"] = data.get("duration_seconds")
            job["cpu_usage_percent"] = data.get("cpu_usage_percent")
            job["memory_used_gb"] = data.get("memory_used_gb")
            job["memory_percent"] = data.get("memory_percent")
    except Exception as e:
        logger.error(f"Error fetching job status: {e}")


@st.fragment(run_every=3)
def auto_refresh_job_status(job_idx):
    """Auto-refreshes job status every 3 seconds without full page reload.
    
    This fragment automatically polls the API for job updates when a job is running.
    Unlike the old blocking approach, this doesn't cause UI flickering.
    
    Args:
        job_idx: Index of the job in st.session_state.jobs
    """
    job = st.session_state.jobs.get(job_idx)
    if job and job.get("job_id"):
        status = job.get("status", "UNKNOWN")
        final_fetch_done = job.get("final_fetch_done", False)
        
        # Use centralized status helper to determine if we should keep polling
        if should_poll_job_status(status, final_fetch_done):
            fetch_job_status(job_idx)
            # If job just became terminal, mark that we've done the final fetch
            from src.services.frontend.status_helpers import is_job_terminal
            if is_job_terminal(status) and not final_fetch_done:
                job["final_fetch_done"] = True

