import os
from dotenv import load_dotenv
from pathlib import Path
import streamlit as st

ENV_PATH = Path(".env")

def load_env():
    load_dotenv(ENV_PATH)

def update_env_var(key, value, env_path=ENV_PATH):
    if not env_path.exists():
        env_path.touch()
    lines = env_path.read_text().splitlines()
    new_lines = []
    found = False
    for line in lines:
        if line.strip().startswith(f"{key}="):
            new_lines.append(f"{key}={value}")
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f"{key}={value}")
    env_path.write_text("\n".join(new_lines) + "\n")

def initialize_session_state():
    load_env()
    default_settings = {
        "advocare_username": os.getenv("ADVOCARE_USERNAME", ""),
        "advocare_password": os.getenv("ADVOCARE_PASSWORD", ""),
        "proxy_user": os.getenv("PROXY_USER", ""),
        "proxy_pass": os.getenv("PROXY_PASS", ""),
        "proxy_host": os.getenv("PROXY_HOST", ""),
        "proxy_port": os.getenv("PROXY_PORT", "33335"),
        "headless": os.getenv("SCRAPER_HEADLESS", "True").lower() == "true",
        "debug": os.getenv("SCRAPER_DEBUG", "False").lower() == "false",
        "debug_limit": os.getenv("SCRAPER_DEBUG_LIMIT", "10")
    }
    for key, val in default_settings.items():
        if key not in st.session_state:
            st.session_state[key] = val

def save_session_state_to_env():
    update_env_var("ADVOCARE_USERNAME", st.session_state["advocare_username"])
    update_env_var("ADVOCARE_PASSWORD", st.session_state["advocare_password"])
    update_env_var("PROXY_USER", st.session_state["proxy_user"])
    update_env_var("PROXY_PASS", st.session_state["proxy_pass"])
    update_env_var("PROXY_HOST", st.session_state["proxy_host"])
    update_env_var("PROXY_PORT", st.session_state["proxy_port"])
    update_env_var("SCRAPER_HEADLESS", str(st.session_state["headless"]).lower())
    update_env_var("SCRAPER_DEBUG", str(st.session_state["debug"]).lower())
    update_env_var("SCRAPER_DEBUG_LIMIT", st.session_state["debug_limit"])

