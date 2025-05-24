import streamlit as st

# ✅ MUST BE FIRST STREAMLIT COMMAND
st.set_page_config(page_title="AdvoCare Dashboard", layout="wide")

# Navigation
pages = [
    st.Page("pages/home.py", title="Home"),
    st.Page("pages/scraping.py", title="Scraping"),
    st.Page("pages/email_generation.py", title="Email Generation"),
    st.Page("pages/settings.py", title="Settings"),
]

pg = st.navigation(pages)
pg.run()
