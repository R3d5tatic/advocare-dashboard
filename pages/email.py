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

# Helper: preview email
def preview_email(pipeline, campaign_name, customer_data):
    """Generate and display email preview."""
    try:
        # Get template handler
        template_handler = pipeline.campaign_executor.template_handler
        
        # Generate email content
        template_data = {
            'first_name': customer_data['fullName'].split(',')[0],
            'last_name': customer_data['fullName'].split(',')[1] if ',' in customer_data['fullName'] else '',
            'email': customer_data['email'],
            'customer_type': customer_data.get('customerType', ''),
            'total_orders': customer_data.get('total_orders', 0),
            'top_product': customer_data.get('top_product', ''),
            'amount_to_next_level': customer_data.get('amountToNextDiscountLevel', 0),
            'next_discount_level': customer_data.get('nextDiscountLevel', 0)
        }
        
        # Select template
        template_name = template_handler.select_intro_template(customer_data)
        
        # Generate email
        email_content = template_handler.generate_email(template_name, template_data)
        
        return {
            'subject': f"Welcome to Advocare - {campaign_name.title()} Campaign",
            'body': email_content,
            'template': template_name,
            'customer': customer_data
        }
    except Exception as e:
        st.error(f"Error generating preview: {str(e)}")
        return None

st.title("📧 Email Automation")

# === Settings ===
with st.expander("⚙️ Email Settings", expanded=False):
    # Test/Production mode
    st.session_state["test_mode"] = st.toggle(
        "Test Mode", 
        value=st.session_state.get("test_mode", True),
        help="When enabled, emails will be sent to the test email address"
    )
    
    # Email limit settings
    st.session_state["email_limit"] = st.number_input(
        "Email Limit per Campaign",
        min_value=1,
        max_value=50,
        value=st.session_state.get("email_limit", 5),
        help="Maximum number of emails to generate per campaign run"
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

# === Operations Section ===
st.subheader("🛠 Run Operations")
col1, col2, col3 = st.columns(3)

# Initialize pipeline
try:
    pipeline = EmailAutomationPipeline(debug=True)
except Exception as e:
    st.error(f"Failed to initialize email automation pipeline: {str(e)}")
    st.stop()

# Convert selection to pipeline format
campaign_map = {
    "All Campaigns": None,
    "New": "new",
    "Dormant": "dormant",
    "Level Up": "level_up"
}
selected_campaign = campaign_map[st.session_state["selected_campaign"]]

with col1:
    if st.button("🚀 Run All", use_container_width=True):
        with st.spinner("Generating emails..."):
            results = pipeline.run_all(test_mode=st.session_state["test_mode"])
            st.session_state["generated_emails"] = results
            st.session_state["last_run_time"] = datetime.now()
            st.experimental_rerun()

with col2:
    if st.button("📨 Run Campaigns", use_container_width=True):
        with st.spinner("Generating campaign emails..."):
            results = pipeline.run_campaigns(selected_campaign, test_mode=st.session_state["test_mode"])
            st.session_state["generated_emails"] = results
            st.session_state["last_run_time"] = datetime.now()
            st.experimental_rerun()

with col3:
    if st.button("📬 Run Follow-ups", use_container_width=True):
        with st.spinner("Generating follow-up emails..."):
            results = pipeline.run_follow_ups(selected_campaign, test_mode=st.session_state["test_mode"])
            st.session_state["generated_emails"] = results
            st.session_state["last_run_time"] = datetime.now()
            st.experimental_rerun()

# === Preview & Verification Section ===
if st.session_state.get("generated_emails"):
    st.subheader("📝 Email Preview & Verification")
    
    # Get generated emails from results
    generated_emails = []
    if isinstance(st.session_state["generated_emails"], dict):
        if "campaign_results" in st.session_state["generated_emails"]:
            for campaign, result in st.session_state["generated_emails"]["campaign_results"].items():
                if result.get("status") == "campaign_executed":
                    generated_emails.extend(result.get("emails", []))
        if "follow_up_results" in st.session_state["generated_emails"]:
            for result in st.session_state["generated_emails"]["follow_up_results"]:
                if result.get("status") == "follow_up_executed":
                    generated_emails.extend(result.get("emails", []))
    
    if generated_emails:
        # Select email to preview
        email_options = {f"{email['to']} - {email['subject']}": email for email in generated_emails}
        selected_email = st.selectbox(
            "Select Email to Preview",
            options=list(email_options.keys()),
            help="Choose an email to preview and verify"
        )
        
        if selected_email:
            email_data = email_options[selected_email]
            
            # Display email details
            st.markdown("### Email Details")
            st.markdown(f"**To:** {email_data['to'] if not st.session_state['test_mode'] else 'Test Email'}")
            st.markdown(f"**Subject:** {email_data['subject']}")
            st.markdown(f"**Template:** {email_data.get('template', 'N/A')}")
            
            # Email content editor
            st.markdown("### Email Content")
            edited_content = st.text_area(
                "Edit email content",
                value=email_data['body'],
                height=400
            )
            
            # Preview the edited content
            with st.expander("Preview Edited Email"):
                st.markdown(edited_content)
            
            # Approval and send
            col1, col2 = st.columns(2)
            with col1:
                if st.button("✅ Approve & Send", use_container_width=True):
                    try:
                        # Send the edited email
                        success = pipeline.smtp_client.send_email(
                            email_data['to'] if not st.session_state['test_mode'] else st.session_state.get('test_email'),
                            email_data['subject'],
                            edited_content
                        )
                        
                        if success:
                            st.success("✅ Email sent successfully!")
                            # Update customer history
                            pipeline.customer_manager.update_customer_history(
                                email_data['to'],
                                email_data.get('campaign', 'unknown'),
                                email_data.get('template', 'unknown')
                            )
                        else:
                            st.error("❌ Failed to send email")
                    except Exception as e:
                        st.error(f"❌ Error sending email: {str(e)}")
            
            with col2:
                if st.button("🔄 Reset to Template", use_container_width=True):
                    st.experimental_rerun()
    else:
        st.info("No emails were generated in the last run")
else:
    st.info("Run a campaign or follow-up operation to generate emails for preview")

# === Results Display ===
if st.session_state.get("last_run_results"):
    st.header("📊 Results")
    st.caption(f"Last run: {st.session_state.last_run_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    results = st.session_state.last_run_results
    
    if isinstance(results, dict) and 'campaign_results' in results:
        # All operations results
        st.subheader("Campaign Results")
        campaign_results = results['campaign_results']
        if isinstance(campaign_results, dict):
            for campaign, result in campaign_results.items():
                st.markdown(f"### {campaign.title()} Campaign")
                if result.get('status') == 'campaign_executed':
                    st.success(f"✅ Sent {result.get('emails_sent', 0)} emails out of {result.get('total_eligible', 0)} eligible customers")
                else:
                    st.info(f"ℹ️ {result.get('status', 'No results')}")
                st.json(result)
        else:
            st.json(campaign_results)
        
        st.subheader("Follow-up Results")
        st.json(results['follow_up_results'])
    else:
        # Single operation results
        if results.get('status') == 'campaign_executed':
            st.success(f"✅ Sent {results.get('emails_sent', 0)} emails out of {results.get('total_eligible', 0)} eligible customers")
        else:
            st.info(f"ℹ️ {results.get('status', 'No results')}")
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
