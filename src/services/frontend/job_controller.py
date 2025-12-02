"""
Job Controller Module
Handles the logic for starting and stopping crawl jobs.
Separated from app.py to avoid circular imports with job_tabs.py.
"""
import streamlit as st
import requests
import time
from src.services.frontend.config import API_URL
from src.services.frontend.brand_utils import load_brand_files

def start_crawl_job(job_idx, skip_rerun=False):
    """Starts a crawl job for the given job index.
    
    Args:
        job_idx: Index of the job in st.session_state.jobs
        skip_rerun: If True, skip the automatic st.rerun() call (for batch operations)
    """
    job = st.session_state.jobs[job_idx]
    
    # Use custom prompt/config if available, otherwise load brand defaults
    if job["custom_prompt"] and job["custom_config"]:
        # Use customized versions
        parsed_prompt = job["custom_prompt"]
        parsed_dev_config = job["custom_config"]
    else:
        # Load brand-specific config and prompt
        _, _, parsed_dev_config, parsed_prompt = load_brand_files(job["brand"])
    
    # Apply debug mode settings to developer config
    if "playwright_options" not in parsed_dev_config:
        parsed_dev_config["playwright_options"] = {}
    
    # Debug mode logic removed from frontend control.
    # Developers use 'make debug-view' which uses docker-compose.override.yml
    # to expose ports, but the browser runs headless by default.
    # To see the browser, one would need to change the code or env vars, 
    # but per user request, we are removing the frontend toggle.
    
    # Normal mode: headless browser, minimal flags
    parsed_dev_config["playwright_options"]["headless"] = True
    parsed_dev_config["playwright_options"]["args"] = [
        "--disable-gpu",
        "--no-sandbox"
    ]
    
    payload = {
        "developer_config": parsed_dev_config,
        "prompt": parsed_prompt,
        "brand_name": job["brand"],
        "category_name": job["category"],
        "start_url": job["start_url"],
        "depth": job["depth"],
        "extract_with_llm": job["extract_llm"],
        "export_excel": job["export_excel"],
    }
    
    try:
        with st.spinner(f"📤 Starting Job {job_idx + 1}..."):
            response = requests.post(f"{API_URL}/jobs/start", json=payload, timeout=60)
            if response.status_code == 202:
                job_data = response.json()
                job["job_id"] = job_data.get("job_id")
                job["status"] = "PENDING"
                job["just_started"] = True  # Flag to show "check logs" message
                st.success(f"✅ Job {job_idx + 1} started: `{job['job_id']}`")
                st.info("👉 **Switch to the 'Live Logs' tab to monitor progress!**")
                # Only rerun if not in batch mode
                if not skip_rerun:
                    st.rerun()
            else:
                st.error(f"❌ API Error ({response.status_code}): {response.text}")
    except requests.exceptions.ConnectionError:
        st.error(f"❌ Cannot connect to API at {API_URL}. Is the backend running?")
    except Exception as e:
        st.error(f"❌ Error starting job: {e}")



def stop_crawl_job(job_idx, skip_rerun=False):
    """Stops a running crawl job.
    
    Args:
        job_idx: Index of the job in st.session_state.jobs
        skip_rerun: If True, skip the automatic st.rerun() call (for batch operations)
    """
    job = st.session_state.jobs[job_idx]
    job_id = job.get("job_id")
    
    if not job_id:
        st.error("❌ No job ID found")
        return
    
    try:
        with st.spinner(f"🛑 Stopping Job {job_idx + 1}..."):
            response = requests.post(f"{API_URL}/jobs/{job_id}/cancel", timeout=10)
            if response.status_code == 200:
                result = response.json()
                if result.get("success"):
                    job["status"] = "CANCELLED"
                    st.success(f"✅ Job {job_idx + 1} stopped successfully")
                    # Only rerun if not in batch mode
                    if not skip_rerun:
                        time.sleep(1)
                        st.rerun()
                else:
                    st.error(f"❌ Failed to stop job: {result.get('message')}")
            else:
                st.error(f"❌ API Error ({response.status_code}): {response.text}")
    except Exception as e:
        st.error(f"❌ Error stopping job: {e}")
