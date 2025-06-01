import streamlit as st
import json
from datetime import datetime
from pathlib import Path

# ✅ MUST BE FIRST STREAMLIT COMMAND
st.set_page_config(page_title="AdvoCare Dashboard", layout="wide")

# Determine current month string (e.g., "05_2025")
current_month_str = datetime.now().strftime("%m_%Y")
profile_path = Path(f"data/historical_data/customer_profiles_{current_month_str}.csv")

# Lock if the file does not exist
st.session_state.email_locked = not profile_path.exists()

# === Page Navigation
pages = [
    st.Page("pages/home.py", title="Home", icon="🏠"),
    st.Page("pages/products.py", title="Advocare Products", icon="🥤"),
    st.Page("pages/scraping.py", title="Scraping", icon="⛏️"),
    st.Page("pages/social_media.py", title="Social Media", icon="🎥"),
]

# === Sidebar UI
with st.sidebar:
    if not st.session_state.email_locked:
        pages.append(
             st.Page("pages/email.py", title="Email Automation", icon="📧")
        )
    else:
        st.warning("Email Automation is locked until the you scrape new data.")

pg = st.navigation(pages)
pg.run()
