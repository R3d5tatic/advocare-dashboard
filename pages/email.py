# pages/2_Email_Generation.py
import streamlit as st
import glob
import os
from pathlib import Path
import sys
import json
from datetime import datetime

from utils.path_manager import path_manager
from email_automation.email_automation_pipeline import EmailAutomationPipeline
from utils.env_state_manager import initialize_session_state, save_session_state_to_env

# Initialize session state
initialize_session_state()

# Helper: logger
def make_step_logger():
    logs = []
    container = st.empty()
    def log_func(msg):
        logs.append(msg)
        container.markdown("```\n" + "\n".join(logs[-10:]) + "\n```")
    return log_func

# Helper: get latest file
def get_latest_file(folder, prefix):
    pattern = os.path.join(folder, f"{prefix}_*.csv")
    files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
    return files[0] if files else None

st.title("📧 Email Automation")

# === Settings ===
with st.expander("⚙️ Email Settings", expanded=False):
    # Test/Production mode
    st.session_state["test_mode"] = st.toggle(
        "Test Mode", 
        value=st.session_state.get("test_mode", True),
        help="When enabled, emails will be sent to the test email address"
    )
    
    # Campaign selection
    st.session_state["selected_campaign"] = st.selectbox(
        "Select Campaign",
        ["All Campaigns", "New", "Dormant", "Level Up"],
        index=st.session_state.get("selected_campaign_index", 0),
        help="Choose a specific campaign or run all campaigns"
    )
    
    # Save Button
    if st.button("💾 Save Settings"):
        save_session_state_to_env()
        st.success("✅ Settings saved!")

# === Individual Operations ===
with st.expander("🛠 Run Individual Operations", expanded=True):
    logger = make_step_logger()
    
    col1, col2, col3 = st.columns(3)
    
    # Convert selection to pipeline format
    campaign_map = {
        "All Campaigns": None,
        "New": "new",
        "Dormant": "dormant",
        "Level Up": "level_up"
    }
    selected_campaign = campaign_map[st.session_state["selected_campaign"]]
    
    # Initialize components
    try:
        pipeline = EmailAutomationPipeline(debug=True)
        logger("✅ Pipeline initialized successfully")
    except Exception as e:
        logger(f"❌ Error initializing pipeline: {str(e)}")
        st.error("Failed to initialize email automation pipeline")
        st.stop()
    
    with col1:
        if st.button("🚀 Run All", use_container_width=True):
            with st.spinner("Running all operations..."):
                try:
                    results = pipeline.run_all(test_mode=st.session_state["test_mode"])
                    st.session_state.last_run_results = results
                    st.session_state.last_run_time = datetime.now()
                    logger("✅ All operations completed successfully")
                except Exception as e:
                    logger(f"❌ Error: {str(e)}")
                    st.error(f"Operation failed: {str(e)}")
    
    with col2:
        if st.button("📨 Run Campaigns", use_container_width=True):
            with st.spinner("Running campaigns..."):
                try:
                    results = pipeline.run_campaigns(selected_campaign, test_mode=st.session_state["test_mode"])
                    st.session_state.last_run_results = results
                    st.session_state.last_run_time = datetime.now()
                    logger("✅ Campaigns completed successfully")
                except Exception as e:
                    logger(f"❌ Error: {str(e)}")
                    st.error(f"Operation failed: {str(e)}")
    
    with col3:
        if st.button("📬 Run Follow-ups", use_container_width=True):
            with st.spinner("Running follow-ups..."):
                try:
                    results = pipeline.run_follow_ups(selected_campaign, test_mode=st.session_state["test_mode"])
                    st.session_state.last_run_results = results
                    st.session_state.last_run_time = datetime.now()
                    logger("✅ Follow-ups completed successfully")
                except Exception as e:
                    logger(f"❌ Error: {str(e)}")
                    st.error(f"Operation failed: {str(e)}")

# === Results Display ===
if st.session_state.get("last_run_results"):
    st.header("📊 Results")
    st.caption(f"Last run: {st.session_state.last_run_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    results = st.session_state.last_run_results
    
    if isinstance(results, dict) and 'campaign_results' in results:
        # All operations results
        with st.expander("Campaign Results", expanded=True):
            campaign_results = results['campaign_results']
            if isinstance(campaign_results, dict):
                for campaign, result in campaign_results.items():
                    with st.expander(f"{campaign.title()} Campaign", expanded=False):
                        st.json(result)
            else:
                st.json(campaign_results)
        
        with st.expander("Follow-up Results", expanded=True):
            st.json(results['follow_up_results'])
    else:
        # Single operation results
        st.json(results)
else:
    st.info("No operations have been run yet. Use the buttons above to start.")

# === Debug Information ===
with st.expander("🔍 Debug Information", expanded=False):
    st.subheader("Current Configuration")
    
    # Load and display automation config
    try:
        config_path = path_manager.get_email_automation_path("config", "automation_config.json")
        with open(config_path, "r") as f:
            config = json.load(f)
        st.json(config)
    except Exception as e:
        st.error(f"Error loading config: {str(e)}")
