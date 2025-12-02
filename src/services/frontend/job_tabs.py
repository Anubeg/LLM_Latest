"""
Multi-Job Tab Rendering - Helper functions for nested tab interface.

This module contains functions for rendering the nested tab interface
with outer tabs for each job and inner tabs for Config/Data Preview/Logs.
"""
import streamlit as st
import pandas as pd
import json
import yaml

# Import from shared modules to avoid circular imports
from src.services.frontend.config import BRANDS
from src.services.frontend.brand_utils import load_brand_files


@st.fragment(run_every=3)
def render_job_config_tab(job_idx):
    """Renders the configuration tab for a job.
    
    This tab auto-refreshes every 3 seconds to update job status and completion messages.
    
    Args:
        job_idx: Index of the job in st.session_state.jobs
    """
    job = st.session_state.jobs[job_idx]
    
    # Fetch latest status if job is active
    if job.get("job_id"):
        from src.services.frontend.job_status_fragment import fetch_job_status
        from src.services.frontend.status_helpers import should_poll_job_status, is_job_terminal
        
        status = job.get("status", "UNKNOWN")
        final_fetch_done = job.get("final_fetch_done", False)
        
        # Poll for updates
        if should_poll_job_status(status, final_fetch_done):
            fetch_job_status(job_idx)
            if is_job_terminal(status) and not final_fetch_done:
                job["final_fetch_done"] = True
    
    # Show "just started" notification banner at the top
    if job.get("just_started", False):
        st.success(f"Job {job_idx + 1} is now running!")
        st.info("Switch to the 'Live Logs' tab to see real-time progress")
        # Reset flag so message doesn't show again
        job["just_started"] = False
    
    st.subheader(f"Job {job_idx + 1} Configuration")
    
    # Top row: Brand and Category Name (equal columns)
    col1, col2 = st.columns(2)
    
    with col1:
        # Brand selector for this job
        brand = st.selectbox(
            "Brand",
            options=list(BRANDS.keys()),
            index=list(BRANDS.keys()).index(job["brand"]),
            key=f"brand_job_{job_idx}"
        )
        job["brand"] = brand
    
    with col2:
        # Category Name
        category = st.text_input(
            "Category Name",
            value=job["category"],
            key=f"category_job_{job_idx}",
            placeholder="e.g., Bearings"
        )
        job["category"] = category
    
    # Second row: Start URL and Crawl Depth (90-10 ratio)
    col_url, col_depth = st.columns([9, 1])
    
    with col_url:
        # Start URL
        start_url = st.text_input(
            "Start URL",
            value=job["start_url"],
            key=f"url_job_{job_idx}",
            placeholder="https://example.com/products"
        )
        job["start_url"] = start_url
    
    with col_depth:
        # Crawl depth
        depth = st.selectbox(
            "Depth",
            options=[1, 2, 3, 4],
            index=[1, 2, 3, 4].index(job["depth"]) if job["depth"] in [1, 2, 3, 4] else 2,
            key=f"depth_job_{job_idx}",
            help="How many levels deep to follow links"
        )
        job["depth"] = depth

    
    # Debug mode selection removed as per user request
    # Developers can use 'make debug-view' for VNC access
    job["debug_mode"] = False


    
    # Options are always enabled (hidden from UI)
    job["extract_llm"] = True
    job["export_excel"] = True
    
    # Customization section
    st.markdown("---")
    st.markdown("**🎨 Advanced Customization:**")
    # Advanced customization
    with st.expander("Advanced Customization", expanded=False):
        st.markdown("Override the default prompt and configuration for this job only.")
        
        # Use columns for side-by-side layout
        col_prompt, col_config = st.columns(2)
        
        with col_prompt:
            # Prompt customization
            st.markdown("**LLM Prompt**")
            
            if job["custom_prompt"]:
                custom_prompt_yaml = job["custom_prompt"]
            else:
                _, raw_prompt, _, _ = load_brand_files(job["brand"])
                custom_prompt_yaml = raw_prompt
            
            custom_prompt_edit = st.text_area(
                "Prompt",
                value=custom_prompt_yaml,
                height=300,
                key=f"prompt_edit_job_{job_idx}",
                help="Edit the LLM prompt for this job",
                label_visibility="collapsed"
            )
            
            col_save1, col_reset1 = st.columns(2)
            with col_save1:
                if st.button("Save", key=f"save_prompt_job_{job_idx}", use_container_width=True):
                    job["custom_prompt"] = custom_prompt_edit
                    st.success("Prompt customized")
                    st.rerun()
            with col_reset1:
                if st.button("Reset", key=f"reset_prompt_job_{job_idx}", use_container_width=True):
                    job["custom_prompt"] = None
                    st.success("Reset to brand default")
                    st.rerun()
        
        with col_config:
            # Config customization
            st.markdown("**Developer Config**")
            
            if job["custom_config"]:
                import yaml
                custom_config_yaml = yaml.dump(job["custom_config"])
            else:
                raw_config, _, _, _ = load_brand_files(job["brand"])
                custom_config_yaml = raw_config
            
            custom_config_edit = st.text_area(
                "Config",
                value=custom_config_yaml,
                height=300,
                key=f"config_edit_job_{job_idx}",
                help="Edit the developer config YAML for this job",
                label_visibility="collapsed"
            )
            
            col_save2, col_reset2 = st.columns(2)
            with col_save2:
                if st.button("Save", key=f"save_config_job_{job_idx}", use_container_width=True):
                    try:
                        import yaml
                        parsed = yaml.safe_load(custom_config_edit) # Use custom_config_edit here
                        job["custom_config"] = parsed
                        st.success("Config customized")
                        st.rerun()
                    except yaml.YAMLError as e:
                        st.error(f"Invalid YAML: {e}")
            with col_reset2:
                if st.button("Reset", key=f"reset_config_job_{job_idx}", use_container_width=True):
                    job["custom_config"] = None
                    st.success("Reset to brand default")
                    st.rerun()
    
    # Show customization status
    if job["custom_prompt"] or job["custom_config"]:
        customizations = []
        if job["custom_prompt"]:
            customizations.append("Prompt")
        if job["custom_config"]:
            customizations.append("Config")
        st.info(f"Custom: {', '.join(customizations)}")

    
    # Start/Stop buttons with proper enabled/disabled states
    st.markdown("---")
    
    # Determine button states based on job status using centralized helper
    from src.services.frontend.status_helpers import is_job_running
    
    # A job is running if it has a job_id and is in a running state
    is_running = bool(job.get("job_id") and is_job_running(job.get("status", "NOT_STARTED")))
    is_not_started = bool(not job.get("job_id") or job.get("status") == "NOT_STARTED")
    
    # Show job status
    from src.services.frontend.status_helpers import is_job_terminal
    
    if is_running:
        st.info(f"🔄 **Job running:** `{job['job_id']}`")
        st.caption(f"Status: {job['status']}")
    elif job.get("job_id") and is_job_terminal(job.get("status", "")):
        # Job has completed - show completion message
        status = job.get("status", "")
        if status.startswith("COMPLETED"):
            st.success(f"✅ **Job completed:** `{job['job_id']}`")
            st.caption(f"Status: {status}")
            # Show performance metrics if available
            if job.get("duration_seconds"):
                minutes = job["duration_seconds"] // 60
                seconds = job["duration_seconds"] % 60
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("⏱️ Duration", f"{minutes}m {seconds}s")
                with col2:
                    cpu = job.get("cpu_usage_percent")
                    if cpu:
                        st.metric("🖥️ CPU", f"{cpu:.1f}%")
                with col3:
                    mem = job.get("memory_used_gb")
                    mem_pct = job.get("memory_percent")
                    if mem and mem_pct:
                        st.metric("💾 Memory", f"{mem:.2f}GB ({mem_pct:.1f}%)")
        elif status.startswith("FAILED"):
            st.error(f"❌ **Job failed:** `{job['job_id']}`")
            st.caption(f"Status: {status}")
        elif status.startswith("CANCELLED"):
            st.warning(f"🛑 **Job cancelled:** `{job['job_id']}`")
            st.caption(f"Status: {status}")
    
    
    # Start and Stop buttons in columns
    col_start, col_stop = st.columns(2)
    
    with col_start:
        start_disabled = is_running  # Disable START when job is running
        if st.button(
            f"▶️ START JOB {job_idx + 1}",
            key=f"start_btn_job_{job_idx}",
            type="primary",
            use_container_width=True,
            disabled=start_disabled
        ):
            if not job["start_url"]:
                st.error("❌ Start URL is required")
            else:
                from src.services.frontend.job_controller import start_crawl_job
                start_crawl_job(job_idx)
    
    with col_stop:
        stop_disabled = not is_running  # Disable STOP when job is not running
        if st.button(
            f"⏹️ STOP JOB {job_idx + 1}",
            key=f"stop_btn_job_{job_idx}",
            type="secondary",
            use_container_width=True,
            disabled=stop_disabled
        ):
            from src.services.frontend.job_controller import stop_crawl_job
            stop_crawl_job(job_idx)




@st.fragment(run_every=3)
def render_job_data_tab(job_idx):
    """Renders the data preview tab for a job.
    
    Args:
        job_idx: Index of the job in st.session_state.jobs
    """
    job = st.session_state.jobs[job_idx]
    
    # Fetch latest status if job is active (running or just completed)
    if job.get("job_id"):
        from src.services.frontend.job_status_fragment import fetch_job_status
        from src.services.frontend.status_helpers import should_poll_job_status, is_job_terminal
        
        status = job.get("status", "UNKNOWN")
        final_fetch_done = job.get("final_fetch_done", False)
        
        # Use centralized status helper
        if should_poll_job_status(status, final_fetch_done):
            fetch_job_status(job_idx)
            if is_job_terminal(status) and not final_fetch_done:
                job["final_fetch_done"] = True
    
    st.subheader(f"📊 Extracted Data - Job {job_idx + 1}")
    
    if not job["job_id"]:
        st.info("👈 Configure and start the job in the Config tab to see extracted data here")
        return
    
    # Show extraction progress
    data_count = len(job["extracted_data"])
    st.metric("Products Extracted", data_count)
    
    if data_count == 0:
        st.info("⏳ Waiting for data extraction to begin...")
        st.caption("Data will appear here in real-time as products are extracted (~5-6 seconds per product)")
    else:
        # Convert to DataFrame and display
        try:
            # Flatten data to match Excel output
            from src.utils.data_transformer import transform_list_to_flat_data
            flat_data = transform_list_to_flat_data(job["extracted_data"])
            
            df = pd.DataFrame(flat_data)
            # Start index from 1
            df.index = df.index + 1
            st.dataframe(
                df,
                use_container_width=True,
                height=500,  # Fixed height with vertical scroll
                hide_index=False
            )
            
            # Download button
            if st.button(f"📥 Download Data (CSV)", key=f"download_job_{job_idx}"):
                csv = df.to_csv(index=False)
                st.download_button(
                    "Download CSV",
                    csv,
                    f"job_{job_idx + 1}_data.csv",
                    "text/csv",
                    key=f"download_csv_job_{job_idx}"
                )
        except Exception as e:
            st.error(f"Error displaying data: {e}")
            st.json(job["extracted_data"])  # Fallback to JSON view


@st.fragment(run_every=3)
def render_job_logs_tab(job_idx):
    """Renders the logs tab for a job.
    
    Args:
        job_idx: Index of the job in st.session_state.jobs
    """
    job = st.session_state.jobs[job_idx]
    
    # Fetch latest status if job is active (running or just completed)
    if job.get("job_id"):
        from src.services.frontend.job_status_fragment import fetch_job_status
        from src.services.frontend.status_helpers import should_poll_job_status, is_job_terminal
        
        status = job.get("status", "UNKNOWN")
        final_fetch_done = job.get("final_fetch_done", False)
        
        # Use centralized status helper
        if should_poll_job_status(status, final_fetch_done):
            fetch_job_status(job_idx)
            if is_job_terminal(status) and not final_fetch_done:
                job["final_fetch_done"] = True
    
    st.subheader(f"📝 Live Logs - Job {job_idx + 1}")
    
    if not job["job_id"]:
        st.info("👈 Start the job in the Config tab to see logs")
        return
    
    # Status indicator
    status = job["status"]
    if "COMPLETED" in status:
        st.success(f"✅ Status: {status}")
        
        # Show performance metrics if available
        if job.get("duration_seconds"):
            minutes = job["duration_seconds"] // 60
            seconds = job["duration_seconds"] % 60
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("⏱️ Duration", f"{minutes}m {seconds}s")
            with col2:
                cpu = job.get("cpu_usage_percent")
                st.metric("🖥️ CPU Usage", f"{cpu:.1f}%" if cpu else "N/A")
            with col3:
                mem = job.get("memory_used_gb")
                mem_pct = job.get("memory_percent")
                st.metric("💾 Memory", f"{mem:.2f} GB ({mem_pct:.1f}%)" if mem else "N/A")
    elif "FAILED" in status:
        st.error(f"❌ Status: {status}")
    elif status == "NOT_STARTED":
        st.info("⏸️ Status: Not Started")
    else:
        st.info(f"🔄 Status: {status}")
    
    # Logs display
    import datetime
    current_time = datetime.datetime.now().strftime("%H:%M:%S")
    st.caption(f"Last updated: {current_time} | Log size: {len(job.get('logs', ''))} chars")
    
    st.markdown("**Console Output:**")
    if job["logs"]:
        import html
        import streamlit.components.v1 as components
        
        # Prepare logs for HTML display (preserve newlines and handle escaping)
        log_content = html.escape(job["logs"])
        
        # Custom HTML with auto-scroll script
        log_html = f"""
        <div id="log-container" style="
            height: 500px;
            overflow-y: auto;
            background-color: #0e1117;
            color: #c9d1d9;
            font-family: 'Courier New', Courier, monospace;
            font-size: 14px;
            padding: 15px;
            border: 1px solid #30363d;
            border-radius: 6px;
            white-space: pre-wrap;
            line-height: 1.5;
            box-sizing: border-box;
        ">
            {log_content}
        </div>
        <script>
            function scrollToBottom() {{
                var container = document.getElementById("log-container");
                if (container) {{
                    container.scrollTop = container.scrollHeight;
                }}
            }}
            // Scroll immediately
            scrollToBottom();
            // And again after a slight delay to ensure rendering
            setTimeout(scrollToBottom, 100);
        </script>
        """
        
        components.html(log_html, height=520)
    else:
        st.info("No logs yet...")


def render_job_interface(job_idx):
    """Renders the complete interface for a single job with nested tabs.
    
    Args:
        job_idx: Index of the job in st.session_state.jobs
    """
    # Inner tabs for this job - Reordered: Config, Live Logs, Data Preview
    tab_labels = ["⚙️ Config", "📝 Live Logs", "📊 Data Preview"]
    tab_config, tab_logs, tab_data = st.tabs(tab_labels)
    
    with tab_config:
        render_job_config_tab(job_idx)
    
    with tab_logs:
        render_job_logs_tab(job_idx)
    
    with tab_data:
        render_job_data_tab(job_idx)

