"""
This module contains the Streamlit frontend for the LLM Powered Web Crawler.

This application provides a user interface for starting and monitoring crawl jobs.
It allows users to select a brand, configure crawl parameters, edit LLM prompts
and developer configurations, and view live logs and job status.
"""
import os
import time
import logging
import requests
import streamlit as st
from streamlit_ace import st_ace
import redis
import yaml
import pandas as pd
import json
from src.utils.resource_calculator import ResourceCalculator
from src.services.frontend.job_tabs import render_job_interface
from src.services.frontend.job_controller import start_crawl_job, stop_crawl_job
from src.services.frontend.config import BRANDS, BASE_APP_DIR, API_URL
from src.services.frontend.brand_utils import load_brand_files
from src.services.frontend.job_status_fragment import fetch_job_status, auto_refresh_job_status

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


# fetch_job_status and auto_refresh_job_status are now imported from job_status_fragment.py




def reset_developer_config():
    """Resets the developer config in the session state to the default for the selected brand."""
    raw_dev_config, _, parsed_dev_config, _ = load_brand_files(st.session_state.selected_brand)
    st.session_state.raw_developer_config_data = raw_dev_config
    st.session_state.parsed_developer_config_data = parsed_dev_config
    st.session_state.editor_key_counter += 1


def reset_prompt():
    """Resets the prompt in the session state to the default for the selected brand."""
    _, raw_prompt, _, parsed_prompt = load_brand_files(st.session_state.selected_brand)
    st.session_state.raw_prompt_text = raw_prompt
    st.session_state.parsed_prompt_text = parsed_prompt
    st.session_state.editor_key_counter += 1


st.set_page_config(page_title="LLM Powered Crawler", layout="wide")

# Initialize session state for single-job compatibility
if "selected_brand" not in st.session_state:
    st.session_state.selected_brand = "Misumi"
if "editor_key_counter" not in st.session_state:
    st.session_state.editor_key_counter = 0
if "view" not in st.session_state:
    st.session_state.view = "jobs"  # Changed from "prompt" to "jobs"
if "category_name" not in st.session_state:
    st.session_state.category_name = ""
if "start_url" not in st.session_state:
    st.session_state.start_url = ""
if "depth" not in st.session_state:
    st.session_state.depth = 1

# Initialize multi-job session state
if "num_parallel_jobs" not in st.session_state:
    st.session_state.num_parallel_jobs = 1

if "jobs" not in st.session_state:
    # Dictionary to track multiple jobs: {job_index: {job_id, status, logs, data, config}}
    st.session_state.jobs = {
        0: {
            "job_id": None,
            "status": "NOT_STARTED",
            "logs": "",
            "extracted_data": [],  # List of extracted product dictionaries
            "brand": "Misumi",
            "start_url": "",
            "depth": 1,
            "category": "",
            "extract_llm": True,
            "export_excel": True,
            "custom_prompt": None,  # Custom prompt for this job (overrides brand default)
            "custom_config": None,  # Custom config for this job (overrides brand default)
            "just_started": False,  # Flag to indicate job was just started
            "debug_mode": None,  # None=use global, True=debug, False=normal
        }
    }

if "active_tab" not in st.session_state:
    st.session_state.active_tab = 0

# Global debug mode (applies to all jobs by default unless individually overridden)
if "global_debug_mode" not in st.session_state:
    st.session_state.global_debug_mode = False  # Default: Normal mode for all jobs


# Load initial data
(
    raw_dev_config,
    raw_prompt,
    parsed_dev_config,
    parsed_prompt,
) = load_brand_files(st.session_state.selected_brand)

if "raw_developer_config_data" not in st.session_state:
    st.session_state.raw_developer_config_data = raw_dev_config
if "parsed_developer_config_data" not in st.session_state:
    st.session_state.parsed_developer_config_data = parsed_dev_config
if "raw_prompt_text" not in st.session_state:
    st.session_state.raw_prompt_text = raw_prompt
if "parsed_prompt_text" not in st.session_state:
    st.session_state.parsed_prompt_text = parsed_prompt

# --- Sidebar ---
with st.sidebar:
    st.header("Configuration")
    
    # Get system resource info (needed for both display and parallel crawls)
    resource_info = ResourceCalculator.get_max_parallel_workers()
    recommended_workers = resource_info["recommended_workers"]
    max_workers = resource_info["max_workers"]
    
    # === SYSTEM RESOURCES ===
    with st.expander("System Resources", expanded=False):
        st.markdown(f"""
**Detected Resources:**
- **CPU Cores:** {resource_info['cpu_count']}
- **Total Memory:** {resource_info['total_memory_gb']} GB
- **Available Memory:** {resource_info['available_memory_gb']} GB

**Capacity:**
- **Recommended:** {recommended_workers} crawls (safe)
- **Caution Zone:** {recommended_workers + 1} to {max_workers - 1} crawls (may cause slowdown)
- **Maximum:** {max_workers} crawls (high risk)

**Technical Details:**
{resource_info['reasoning']}
        """)
        st.caption("Tip: Close other programs to increase available memory")
    
    st.divider()
    
    st.markdown("**Parallel Crawls**")
    
    # Parallel crawl selector (compact)
    num_parallel = st.selectbox(
        "Crawls",
        options=list(range(1, max_workers + 1)),
        index=min(st.session_state.num_parallel_jobs - 1, max_workers - 1),
        help=f"Recommended: {recommended_workers}",
        key="num_parallel_selector",
        label_visibility="collapsed"
    )
    
    # Show compact warning/success
    if num_parallel > recommended_workers:
        st.caption("⚠️ Above limit")
    elif num_parallel == recommended_workers:
        st.caption("✅ Optimal")
    else:
        st.caption("✅ Safe")
    
    
    # Update job slots if parallel count changed
    if num_parallel != st.session_state.num_parallel_jobs:
        st.session_state.num_parallel_jobs = num_parallel
        # Initialize job slots for new parallel count
        for i in range(num_parallel):
            if i not in st.session_state.jobs:
                st.session_state.jobs[i] = {
                    "job_id": None,
                    "status": "NOT_STARTED",
                    "logs": "",
                    "extracted_data": [],
                    "brand": "Misumi",
                    "start_url": "",
                    "depth": 1,
                    "category": "",
                    "extract_llm": True,
                    "export_excel": True,
                    "custom_prompt": None,
                    "custom_config": None,
                    "just_started": False,
                    "debug_mode": None,  # None means use global setting
                }
        st.rerun()


    st.divider()
    
    # === BATCH ACTIONS ===
    # Batch Actions Section - wrapped in fragment for auto-refresh
    @st.fragment(run_every=3)
    def render_batch_actions():
        """Renders batch action buttons that auto-refresh to reflect job status changes."""
        if st.session_state.num_parallel_jobs > 1:
            st.subheader("Batch Actions")
            
            # Import status helper
            from src.services.frontend.status_helpers import is_job_running
            
            # Count jobs that can be started/stopped
            can_start_count = 0
            can_stop_count = 0
            
            for job_idx in range(st.session_state.num_parallel_jobs):
                job = st.session_state.jobs.get(job_idx)
                if job:
                    # Use centralized status helper
                    is_running = bool(job.get("job_id") and is_job_running(job.get("status", "NOT_STARTED")))
                    
                    if not is_running:
                        can_start_count += 1
                    if is_running:
                        can_stop_count += 1
            
            # START ALL button
            start_all_disabled = can_start_count == 0
            if st.button(
                f"START ALL ({can_start_count})",
                key="start_all_jobs_btn",
                type="primary",
                use_container_width=True,
                disabled=start_all_disabled
            ):
                # Start all jobs that aren't running
                started_count = 0
                for job_idx in range(st.session_state.num_parallel_jobs):
                    job = st.session_state.jobs.get(job_idx)
                    if job:
                        # Use status helper
                        is_running = bool(job.get("job_id") and is_job_running(job.get("status", "NOT_STARTED")))
                        if not is_running and job.get("start_url"):
                            start_crawl_job(job_idx, skip_rerun=True)  # Skip rerun for batch mode
                            started_count += 1
                
                if started_count > 0:
                    st.success(f"Started {started_count} job(s)")
                    time.sleep(1)
                    st.rerun()
                else:
                    st.warning("No jobs to start")
            
            # STOP ALL button
            stop_all_disabled = can_stop_count == 0
            if st.button(
                f"STOP ALL ({can_stop_count})",
                key="stop_all_jobs_btn",
                type="secondary",
                use_container_width=True,
                disabled=stop_all_disabled
            ):
                # Stop all running jobs
                stopped_count = 0
                for job_idx in range(st.session_state.num_parallel_jobs):
                    job = st.session_state.jobs.get(job_idx)
                    if job:
                        # Use status helper
                        is_running = bool(job.get("job_id") and is_job_running(job.get("status", "NOT_STARTED")))
                        if is_running:
                            stop_crawl_job(job_idx, skip_rerun=True)  # Skip rerun for batch mode
                            stopped_count += 1
                
                if stopped_count > 0:
                    st.success(f"Stopped {stopped_count} job(s)")
                    time.sleep(1)
                    st.rerun()
    
    # Render the fragment
    render_batch_actions()


# --- Main Content ---
st.title("🤖 LLM Powered Smart Web Crawler")

# Determine which view to show based on session state
if st.session_state.view == "jobs":
    # Jobs view - fragment-based auto-refresh handles updates without page reloads
    num_jobs = st.session_state.num_parallel_jobs

    # Global auto-refresh for all jobs (runs every 3 seconds)
    # This ensures status updates even when not viewing the Logs tab
    @st.fragment(run_every=3)
    def global_job_status_refresh():
        """Auto-refresh status for all active jobs."""
        from src.services.frontend.job_status_fragment import fetch_job_status
        from src.services.frontend.status_helpers import should_poll_job_status
        
        for job_idx in range(num_jobs):
            job = st.session_state.jobs.get(job_idx)
            if job and job.get("job_id"):
                status = job.get("status", "UNKNOWN")
                final_fetch_done = job.get("final_fetch_done", False)
                
                # Use centralized status helper
                if should_poll_job_status(status, final_fetch_done):
                    fetch_job_status(job_idx)
                    # Mark final fetch done if job is now terminal
                    from src.services.frontend.status_helpers import is_job_terminal
                    if is_job_terminal(status) and not final_fetch_done:
                        job["final_fetch_done"] = True
    
    # Invoke the auto-refresh
    global_job_status_refresh()
    
    if num_jobs == 1:
        # Single job - no outer tabs needed
        st.markdown("---")
        render_job_interface(0)
    else:
        # Multiple jobs - create outer tabs
        st.markdown("---")
        job_tab_labels = [f"Job {i+1}" for i in range(num_jobs)]
        job_tabs = st.tabs(job_tab_labels)
        
        for job_idx, job_tab in enumerate(job_tabs):
            with job_tab:
                render_job_interface(job_idx)

elif st.session_state.view == "prompt":
    # Editor view for prompts
    st.header("📝 LLM Prompt Configuration")
    st.caption(f"Brand: {st.session_state.selected_brand}")
    
    prompt_editor_content = st_ace(
        value=st.session_state.raw_prompt_text,
        language="yaml",
        theme="github",
        height=600,
        key=f"prompt_editor_{st.session_state.editor_key_counter}",
        show_print_margin=True,
    )
    
    if prompt_editor_content != st.session_state.raw_prompt_text:
        st.session_state.raw_prompt_text = prompt_editor_content
        try:
            new_prompt_yaml = yaml.safe_load(prompt_editor_content)
            st.session_state.parsed_prompt_text = new_prompt_yaml.get("prompt_text", "") if new_prompt_yaml else ""
            st.success("✅ YAML valid and loaded")
        except yaml.YAMLError as e:
            st.error(f"❌ Invalid YAML: {e}")
        st.rerun()
    
    if st.button("🔄 Reset to Default", use_container_width=True, key="btn_reset_prompt"):
        reset_prompt()
        st.rerun()

elif st.session_state.view == "developer_config":
    # Editor view for developer config
    st.header("⚙️ Developer Configuration")
    st.caption(f"Brand: {st.session_state.selected_brand}")
    
    developer_config_editor_content = st_ace(
        value=st.session_state.raw_developer_config_data,
        language="yaml",
        theme="github",
        height=600,
        key=f"developer_config_editor_{st.session_state.editor_key_counter}",
        show_print_margin=True,
    )
    
    if developer_config_editor_content != st.session_state.raw_developer_config_data:
        st.session_state.raw_developer_config_data = developer_config_editor_content
        try:
            new_parsed_developer_config = yaml.safe_load(developer_config_editor_content)
            st.session_state.parsed_developer_config_data = new_parsed_developer_config if new_parsed_developer_config else {}
            st.success("✅ YAML valid and loaded")
        except yaml.YAMLError as e:
            st.error(f"❌ Invalid YAML: {e}")
        st.rerun()
    
    if st.button("🔄 Reset to Default", use_container_width=True, key="btn_reset_config"):
        reset_developer_config()
        st.rerun()

else:
    # Default/welcome view
    st.info("👈 Use the sidebar to configure parallel crawls and start jobs")
    
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("📖 How to use:")
        st.markdown("""
        1. **Select number of parallel crawls** in the sidebar
        2. **Configure each job** in its own tab
        3. **Enter Start URL** for each crawl
        4. **Set crawl depth** - how many levels to follow links
        5. **Click START JOB** for each crawl
        
        Switch between tabs to view Data Preview and Live Logs!
        """)
    
    with col2:
        st.subheader("🎯 Features:")
        st.markdown("""
        ✅ **Multi-crawl support** - Run multiple sites in parallel  
        ✅ **Real-time data preview** - See extracted products live  
        ✅ **Live logs** - Monitor crawl progress  
        ✅ **Resource-aware** - Auto-detects system capacity  
        ✅ **LLM extraction** - AI-powered data extraction  
        ✅ **Excel export** - Download results easily  
        """)
    
    # Button to switch to jobs view
    if st.button("🚀 Go to Jobs", type="primary", use_container_width=True, key="btn_goto_jobs_welcome"):
        st.session_state.view = "jobs"
        st.rerun()

