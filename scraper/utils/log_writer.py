import os
import datetime
from utils.path_manager import path_manager
import streamlit as st

LOG_DIR = path_manager.get_path("scraper", "logs")
LOG_DIR.mkdir(parents=True, exist_ok=True)

def get_log_file_path():
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return LOG_DIR / f"scrape_log_{timestamp}.log"

def make_dual_logger(streamlit_enabled=True, max_lines=100):
    """
    Returns a log_func that writes to both Streamlit (if enabled) and a rotating log file.
    """
    log_file_path = get_log_file_path()
    log_file = open(log_file_path, "a", encoding="utf-8")
    logs = []
    container = st.empty() if streamlit_enabled else None

    def log(msg: str):
        timestamped = f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {msg}"
        log_file.write(timestamped + "\n")
        log_file.flush()

        if streamlit_enabled:
            logs.append(timestamped)
            container.markdown("```\n" + "\n".join(logs[-max_lines:]) + "\n```")

    log.file_path = str(log_file_path)  # Attach path for later display/download
    return log