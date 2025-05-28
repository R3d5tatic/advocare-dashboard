# pages/2_Email_Generation.py
import streamlit as st
from email_automation.EmailGeneration import generate_emails
from email_automation.EmailTemplate import load_templates, save_template
from config import CAMPAIGN_CONFIG  # Assuming a dict in config.py

st.title("📧 Email Campaign Generator")

with st.expander("🔧 Campaign Config"):
    subject = st.text_input("Subject Line", CAMPAIGN_CONFIG.get("subject", ""))
    sender = st.text_input("Sender Name", CAMPAIGN_CONFIG.get("sender_name", ""))
    intro = st.text_area("Intro Text", CAMPAIGN_CONFIG.get("intro_text", ""))

    if st.button("💾 Save Config"):
        CAMPAIGN_CONFIG["subject"] = subject
        CAMPAIGN_CONFIG["sender_name"] = sender
        CAMPAIGN_CONFIG["intro_text"] = intro
        save_template(CAMPAIGN_CONFIG)
        st.success("Campaign config saved!")

st.subheader("📬 Generate Emails")
if st.button("Run Email Generation"):
    generated = generate_emails()
    for email in generated:
        st.markdown("---")
        st.write(f"To: {email['to']}")
        st.write(email["subject"])
        st.code(email["body"], language="html")
        email["approved"] = st.checkbox("✅ Approve", key=email["to"])

    if st.button("🚀 Send Approved Emails"):
        approved = [e for e in generated if e.get("approved")]
        # call your sender
        st.success(f"Sent {len(approved)} emails.")
