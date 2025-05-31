import streamlit as st

# ✅ MUST BE FIRST STREAMLIT COMMAND
st.set_page_config(page_title="AdvoCare Dashboard", layout="wide")

# Navigation
pages = [
    st.Page("pages/home.py", title="Home", icon="🏠"),
    st.Page("pages/products.py", title="Advocare Products", icon="🥤"),
    st.Page("pages/scraping.py", title="Scraping", icon="⛏️"),
    st.Page("pages/email.py", title="Email Automation", icon="📧"),
    st.Page("pages/social_media.py", title="Social Media", icon="🎥"),
]

pg = st.navigation(pages)
pg.run()
