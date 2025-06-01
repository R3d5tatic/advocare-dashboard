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
        "username": st.secrets.get("ADVOCARE_USERNAME") or os.getenv("ADVOCARE_USERNAME", ""),
        "password": st.secrets.get("ADVOCARE_PASSWORD") or os.getenv("ADVOCARE_PASSWORD", ""),
        "proxy_user": st.secrets.get("PROXY_USER") or os.getenv("PROXY_USER", ""),
        "proxy_pass": st.secrets.get("PROXY_PASS") or os.getenv("PROXY_PASS", ""),
        "proxy_host": st.secrets.get("PROXY_HOST") or os.getenv("PROXY_HOST", ""),
        "proxy_port": st.secrets.get("PROXY_PORT") or os.getenv("PROXY_PORT", "33335"),
        "headless": st.secrets.get("HEADLESS") or os.getenv("HEADLESS", "true").lower() == "true"
    }
    for key, val in default_settings.items():
        if key not in st.session_state:
            st.session_state[key] = val

def save_session_state_to_env():
    update_env_var("ADVOCARE_USERNAME", st.session_state["username"])
    update_env_var("ADVOCARE_PASSWORD", st.session_state["password"])
    update_env_var("PROXY_USER", st.session_state["proxy_user"])
    update_env_var("PROXY_PASS", st.session_state["proxy_pass"])
    update_env_var("PROXY_HOST", st.session_state["proxy_host"])
    update_env_var("PROXY_PORT", st.session_state["proxy_port"])
    update_env_var("HEADLESS", str(st.session_state["headless"]).lower())