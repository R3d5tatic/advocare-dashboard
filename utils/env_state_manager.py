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
        "username": os.getenv("ADVOCARE_USERNAME", ""),
        "password": os.getenv("ADVOCARE_PASSWORD", ""),
        "proxy_user": os.getenv("PROXY_USER", ""),
        "proxy_pass": os.getenv("PROXY_PASS", ""),
        "proxy_host": os.getenv("PROXY_HOST", ""),
        "proxy_port": os.getenv("PROXY_PORT", "33335"),
        "headless": os.getenv("HEADLESS", "true").lower() == "true"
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

def initialize_social_media_session_state():
    """Initialize session state for social media API credentials."""
    load_env()
    social_media_settings = {
        # OpenAI for AI content generation
        "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
        
        # Video AI services
        "runway_api_key": os.getenv("RUNWAY_API_KEY", ""),
        "synthesia_api_key": os.getenv("SYNTHESIA_API_KEY", ""),
        "custom_video_ai_api_key": os.getenv("CUSTOM_VIDEO_AI_API_KEY", ""),
        "custom_video_ai_url": os.getenv("CUSTOM_VIDEO_AI_URL", ""),
        
        # Twitter/X API
        "twitter_api_key": os.getenv("TWITTER_API_KEY", ""),
        "twitter_api_secret": os.getenv("TWITTER_API_SECRET", ""),
        "twitter_access_token": os.getenv("TWITTER_ACCESS_TOKEN", ""),
        "twitter_access_token_secret": os.getenv("TWITTER_ACCESS_TOKEN_SECRET", ""),
        "twitter_bearer_token": os.getenv("TWITTER_BEARER_TOKEN", ""),
        
        # Facebook/Instagram API
        "facebook_access_token": os.getenv("FACEBOOK_ACCESS_TOKEN", ""),
        "facebook_page_id": os.getenv("FACEBOOK_PAGE_ID", ""),
        "instagram_account_id": os.getenv("INSTAGRAM_ACCOUNT_ID", ""),
        "facebook_app_id": os.getenv("FACEBOOK_APP_ID", ""),
        "facebook_app_secret": os.getenv("FACEBOOK_APP_SECRET", ""),
        
        # YouTube API
        "youtube_api_key": os.getenv("YOUTUBE_API_KEY", ""),
        "youtube_access_token": os.getenv("YOUTUBE_ACCESS_TOKEN", ""),
        "youtube_refresh_token": os.getenv("YOUTUBE_REFRESH_TOKEN", ""),
        "youtube_client_id": os.getenv("YOUTUBE_CLIENT_ID", ""),
        "youtube_client_secret": os.getenv("YOUTUBE_CLIENT_SECRET", "")
    }
    
    for key, val in social_media_settings.items():
        if key not in st.session_state:
            st.session_state[key] = val

def save_social_media_session_state_to_env():
    """Save social media API credentials from session state to environment file."""
    # OpenAI
    update_env_var("OPENAI_API_KEY", st.session_state.get("openai_api_key", ""))
    
    # Video AI services
    update_env_var("RUNWAY_API_KEY", st.session_state.get("runway_api_key", ""))
    update_env_var("SYNTHESIA_API_KEY", st.session_state.get("synthesia_api_key", ""))
    update_env_var("CUSTOM_VIDEO_AI_API_KEY", st.session_state.get("custom_video_ai_api_key", ""))
    update_env_var("CUSTOM_VIDEO_AI_URL", st.session_state.get("custom_video_ai_url", ""))
    
    # Twitter/X API
    update_env_var("TWITTER_API_KEY", st.session_state.get("twitter_api_key", ""))
    update_env_var("TWITTER_API_SECRET", st.session_state.get("twitter_api_secret", ""))
    update_env_var("TWITTER_ACCESS_TOKEN", st.session_state.get("twitter_access_token", ""))
    update_env_var("TWITTER_ACCESS_TOKEN_SECRET", st.session_state.get("twitter_access_token_secret", ""))
    update_env_var("TWITTER_BEARER_TOKEN", st.session_state.get("twitter_bearer_token", ""))
    
    # Facebook/Instagram API
    update_env_var("FACEBOOK_ACCESS_TOKEN", st.session_state.get("facebook_access_token", ""))
    update_env_var("FACEBOOK_PAGE_ID", st.session_state.get("facebook_page_id", ""))
    update_env_var("INSTAGRAM_ACCOUNT_ID", st.session_state.get("instagram_account_id", ""))
    update_env_var("FACEBOOK_APP_ID", st.session_state.get("facebook_app_id", ""))
    update_env_var("FACEBOOK_APP_SECRET", st.session_state.get("facebook_app_secret", ""))
    
    # YouTube API
    update_env_var("YOUTUBE_API_KEY", st.session_state.get("youtube_api_key", ""))
    update_env_var("YOUTUBE_ACCESS_TOKEN", st.session_state.get("youtube_access_token", ""))
    update_env_var("YOUTUBE_REFRESH_TOKEN", st.session_state.get("youtube_refresh_token", ""))
    update_env_var("YOUTUBE_CLIENT_ID", st.session_state.get("youtube_client_id", ""))
    update_env_var("YOUTUBE_CLIENT_SECRET", st.session_state.get("youtube_client_secret", ""))

def get_social_media_credentials_status():
    """Get status of social media API credentials configuration."""
    load_env()
    
    credentials_status = {
        "openai": {
            "configured": bool(os.getenv("OPENAI_API_KEY")),
            "required": True,
            "description": "Required for AI content generation"
        },
        "runway_ml": {
            "configured": bool(os.getenv("RUNWAY_API_KEY")),
            "required": False,
            "description": "Optional for AI video generation"
        },
        "synthesia": {
            "configured": bool(os.getenv("SYNTHESIA_API_KEY")),
            "required": False,
            "description": "Optional for AI video generation"
        },
        "twitter": {
            "configured": bool(os.getenv("TWITTER_API_KEY") and os.getenv("TWITTER_API_SECRET")),
            "required": False,
            "description": "Required for Twitter/X posting"
        },
        "facebook": {
            "configured": bool(os.getenv("FACEBOOK_ACCESS_TOKEN") and os.getenv("FACEBOOK_PAGE_ID")),
            "required": False,
            "description": "Required for Facebook posting"
        },
        "instagram": {
            "configured": bool(os.getenv("FACEBOOK_ACCESS_TOKEN") and os.getenv("INSTAGRAM_ACCOUNT_ID")),
            "required": False,
            "description": "Required for Instagram posting"
        },
        "youtube": {
            "configured": bool(os.getenv("YOUTUBE_API_KEY") and os.getenv("YOUTUBE_CLIENT_ID")),
            "required": False,
            "description": "Required for YouTube posting"
        }
    }
    
    return credentials_status
