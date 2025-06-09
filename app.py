import yaml
import streamlit as st
import streamlit_authenticator as stauth

from utils.path_manager import path_manager
from yaml.loader import SafeLoader
from datetime import datetime

# === Streamlit config
st.set_page_config(page_title="AdvoCare Dashboard", layout="wide")

# === Load Auth Config
# Only for local dev
if not st.secrets.load_if_toml_exists():
    print("Loading local secrets...")
    with open("secrets/config.yml") as file:
        config = yaml.load(file, Loader=SafeLoader)
else:
    print("Loading Streamlit secrets...")
    config = st.secrets

# === Set up authentication
authenticator = stauth.Authenticate(
    config['credentials'],
    config['cookie']['name'],
    config['cookie']['key'],
    config['cookie']['expiry_days'],
)

# === Login Interface
try:    
    authenticator.login(location="main", key="login")
except Exception as e:
    st.error("Authentication error")
    st.stop()

# === Check authentication status
if st.session_state.get("authentication_status"):
    authenticator.logout("Logout", location="sidebar")
    st.sidebar.success(f"Welcome, {st.session_state.get('name')}!")

    # === Determine if email tool is locked
    current_month_str = datetime.now().strftime("%m_%Y")
    profile_path = path_manager.get_path(f"data/historical_data/customer_profiles_{current_month_str}.csv")
    st.session_state.email_locked = not profile_path.exists()

    # === Define navigation pages
    pages = [
        st.Page("pages/home.py", title="Home", icon="🏠"),
        st.Page("pages/products.py", title="Advocare Products", icon="🥤"),
        st.Page("pages/scraping.py", title="Scraping", icon="⛏️"),
        st.Page("pages/social_media.py", title="Social Media", icon="🎥"),
    ]

    if not st.session_state.email_locked:
        pages.append(
            st.Page("pages/email.py", title="Email Automation", icon="📧")
        )
    else:
        st.sidebar.warning("📧 Email Automation is locked until you scrape new data.")

    # === Run navigation
    pg = st.navigation(pages)
    pg.run()

elif st.session_state.get("authentication_status") is False:
    st.error("Username or password is incorrect.")

elif st.session_state.get("authentication_status") is None:
    st.warning("Please enter your username and password.")