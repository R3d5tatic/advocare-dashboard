# pages/2_Email_Generation.py
import streamlit as st
import glob
import os
from pathlib import Path
import sys
import json
from datetime import datetime
import logging
import time  # Add this import

from utils.path_manager import path_manager
from email_automation.email_automation_pipeline import EmailAutomationPipeline
from utils.env_state_manager import initialize_session_state, save_session_state_to_env

# Initialize session state
initialize_session_state()

# Setup logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - [%(filename)s] - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Disable unnecessary logs
logging.getLogger('openai').setLevel(logging.WARNING)
logging.getLogger('httpx').setLevel(logging.WARNING)
logging.getLogger('httpcore').setLevel(logging.WARNING)
logging.getLogger('urllib3').setLevel(logging.WARNING)
logging.getLogger('requests').setLevel(logging.WARNING)
logging.getLogger('smtplib').setLevel(logging.WARNING)
logging.getLogger('email').setLevel(logging.WARNING)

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
with st.expander("⚙️ Settings", expanded=False):
    # Create tabs
    email_tab, template_tab, config_tab = st.tabs(["📧 Email Settings", "📝 Templates", "⚙️ Configurations"])
    
    # Email Settings Tab
    with email_tab:
        # Test/Production mode with enhanced UI
        col1, col2 = st.columns([1, 3])
        with col1:
            test_mode = st.toggle(
                "Test Mode", 
                value=st.session_state.get("test_mode", True),
                help="When enabled, emails will be sent to the test email address and you can run individual campaigns"
            )
            if test_mode != st.session_state.get("test_mode"):
                logger.debug(f"Test mode changed to: {test_mode}")
                st.session_state["test_mode"] = test_mode
                # Reset campaign selection when switching modes
                st.session_state["selected_campaign"] = "All Campaigns"
                st.session_state["selected_campaign_index"] = 0
                
        with col2:
            if test_mode:
                st.info("🔬 Test Mode: You can run individual campaigns and follow-ups for testing purposes.")
            else:
                st.success("🚀 Production Mode: All campaigns and follow-ups will run automatically.")
        
        # Email limit settings
        email_limit = st.number_input(
            "Email Limit per Campaign",
            min_value=1,
            max_value=50,
            value=st.session_state.get("email_limit", 5),
            help="Maximum number of emails to generate per campaign run"
        )
        if email_limit != st.session_state.get("email_limit"):
            logger.debug(f"Email limit changed to: {email_limit}")
            st.session_state["email_limit"] = email_limit
        
        # Campaign selection (will be conditionally shown in Phase 1B)
        selected_campaign = st.selectbox(
            "Select Campaign",
            ["All Campaigns", "New", "Dormant", "Level Up"],
            index=st.session_state.get("selected_campaign_index", 0),
            help="Choose a specific campaign or run all campaigns"
        )
        if selected_campaign != st.session_state.get("selected_campaign"):
            logger.debug(f"Selected campaign changed to: {selected_campaign}")
            st.session_state["selected_campaign"] = selected_campaign
            st.session_state["selected_campaign_index"] = ["All Campaigns", "New", "Dormant", "Level Up"].index(selected_campaign)
    
    # Templates Tab
    with template_tab:
        # Template type selection
        template_type = st.radio(
            "Select Template Type",
            ["Email Templates", "Prompt Templates"],
            horizontal=True,
            key="template_type"
        )
        
        # Campaign selection for templates
        template_campaign = st.selectbox(
            "Select Campaign",
            ["New", "Dormant", "Level Up"],
            key="template_campaign"
        )
        
        # Convert display name to folder name
        campaign_folder_map = {
            "New": "new",
            "Dormant": "dormant",
            "Level Up": "level_up"
        }
        campaign_folder = campaign_folder_map[template_campaign]
        
        # Get the correct path based on template type
        if template_type == "Email Templates":
            base_path = path_manager.get_email_automation_path("campaigns", campaign_folder, "email_templates")
        else:  # Prompt Templates
            base_path = path_manager.get_email_automation_path("campaigns", campaign_folder, "prompt_templates")
        
        try:
            # Get available templates
            templates = [f for f in os.listdir(base_path) if f.endswith('.txt')]
            
            if templates:
                selected_template = st.selectbox(
                    "Select Template",
                    templates,
                    key="selected_template"
                )
                
                # Load and display template content
                template_path = os.path.join(base_path, selected_template)
                with open(template_path, 'r', encoding='utf-8') as f:
                    template_content = f.read()
                
                # Template editor
                edited_template = st.text_area(
                    "Edit Template",
                    value=template_content,
                    height=400,
                    key="template_editor"
                )
                
                # Save template button
                if st.button("💾 Save Template", key="save_template"):
                    try:
                        with open(template_path, 'w', encoding='utf-8') as f:
                            f.write(edited_template)
                        st.success("✅ Template saved successfully!")
                    except Exception as e:
                        st.error(f"❌ Error saving template: {str(e)}")
            else:
                st.warning(f"No {template_type.lower()} found for this campaign.")
                
        except FileNotFoundError:
            st.error(f"❌ Template directory not found: {base_path}")
        except Exception as e:
            st.error(f"❌ Error loading templates: {str(e)}")
    
    # Configurations Tab
    with config_tab:
        # Select configuration file
        config_file = st.selectbox(
            "Select Configuration",
            ["automation_config.json", "campaign_config.json"],
            key="config_file"
        )
        
        # Load and display configuration
        config_path = path_manager.get_email_automation_path("config", config_file)
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config_content = f.read()
            
            # Configuration editor
            edited_config = st.text_area(
                "Edit Configuration",
                value=config_content,
                height=400,
                key="config_editor"
            )
            
            # Save configuration button
            if st.button("💾 Save Configuration", key="save_config"):
                try:
                    # Validate JSON before saving
                    json.loads(edited_config)  # This will raise an error if JSON is invalid
                    with open(config_path, 'w', encoding='utf-8') as f:
                        f.write(edited_config)
                    st.success("✅ Configuration saved successfully!")
                except json.JSONDecodeError:
                    st.error("❌ Invalid JSON format. Please check your configuration.")
                except Exception as e:
                    st.error(f"❌ Error saving configuration: {str(e)}")
        except Exception as e:
            st.error(f"❌ Error loading configuration: {str(e)}")
    
    # Save Button (for all settings)
    if st.button("💾 Save All Settings"):
        save_session_state_to_env()
        logger.debug("Settings saved to environment")
        st.success("✅ All settings saved!")

# === Operations Section ===
st.subheader("🛠 Run Operations")

def run_all_production(pipeline, email_limit):
    """Run all campaigns and follow-ups in production mode."""
    with st.spinner("Running all campaigns and follow-ups..."):
        try:
            logger.debug("Starting production run_all with email_limit: %s", email_limit)
            
            # First run all campaigns
            campaign_results = {}
            for campaign in ['new', 'dormant', 'level_up']:
                logger.debug(f"Running campaign: {campaign}")
                result = pipeline.run_campaigns(
                    campaign_name=campaign,
                    test_mode=False,
                    email_limit=email_limit
                )
                campaign_results[campaign] = result
            
            # Then run follow-ups for each campaign
            follow_up_results = {}
            for campaign in ['new', 'dormant', 'level_up']:
                logger.debug(f"Running follow-ups for campaign: {campaign}")
                result = pipeline.run_follow_ups(
                    campaign_name=campaign,
                    test_mode=False,
                    email_limit=email_limit
                )
                follow_up_results[campaign] = result
            
            # Combine results
            results = {
                'campaign_results': campaign_results,
                'follow_up_results': follow_up_results
            }
            
            # Extract emails from results
            generated_emails = []
            
            # Handle campaign results
            if "campaign_results" in results:
                logger.debug("Processing campaign results: %s", results["campaign_results"])
                for campaign, result in results["campaign_results"].items():
                    logger.debug("Processing campaign %s: %s", campaign, result)
                    if result.get("status") == "campaign_executed":
                        campaign_emails = result.get("emails", [])
                        logger.debug("Found %d emails for campaign %s", len(campaign_emails), campaign)
                        generated_emails.extend(campaign_emails)
                    elif result.get("status") == "no_eligible_customers":
                        logger.debug("No eligible customers for campaign %s", campaign)
            
            # Handle follow-up results
            if "follow_up_results" in results:
                logger.debug("Processing follow-up results: %s", results["follow_up_results"])
                for campaign, result in results["follow_up_results"].items():
                    logger.debug("Processing follow-ups for campaign %s: %s", campaign, result)
                    if result.get("status") == "follow_up_executed":
                        follow_up_emails = result.get("emails", [])
                        logger.debug("Found %d follow-up emails for campaign %s", len(follow_up_emails), campaign)
                        generated_emails.extend(follow_up_emails)
                    elif result.get("status") == "no_follow_up_needed":
                        logger.debug("No follow-ups needed for campaign %s", campaign)
            
            # Update session state
            logger.debug("Total emails generated: %d", len(generated_emails))
            st.session_state["generated_emails"] = generated_emails
            st.session_state["last_run_time"] = datetime.now()
            
            # Show summary
            if generated_emails:
                st.success(f"✅ Generated {len(generated_emails)} emails across all campaigns and follow-ups")
                return True
            else:
                st.warning("No emails were generated. This could be because:")
                st.markdown("""
                - No eligible customers found for any campaign
                - No follow-ups needed at this time
                - Email limit reached
                """)
                return False
                
        except Exception as e:
            logger.error("Error in run_all_production: %s", str(e), exc_info=True)
            st.error(f"Error running campaigns: {str(e)}")
            return False

def run_all_test(pipeline, email_limit):
    """Run all campaigns and follow-ups in test mode."""
    with st.spinner("Running all campaigns and follow-ups in test mode..."):
        try:
            logger.debug("Starting test run_all with email_limit: %s", email_limit)
            
            # First run all campaigns
            campaign_results = {}
            for campaign in ['new', 'dormant', 'level_up']:
                logger.debug(f"Running campaign: {campaign}")
                result = pipeline.run_campaigns(
                    campaign_name=campaign,
                    test_mode=True,
                    email_limit=email_limit
                )
                campaign_results[campaign] = result
            
            # Then run follow-ups for each campaign
            follow_up_results = {}
            for campaign in ['new', 'dormant', 'level_up']:
                logger.debug(f"Running follow-ups for campaign: {campaign}")
                result = pipeline.run_follow_ups(
                    campaign_name=campaign,
                    test_mode=True,
                    email_limit=email_limit
                )
                follow_up_results[campaign] = result
            
            # Combine results
            results = {
                'campaign_results': campaign_results,
                'follow_up_results': follow_up_results
            }
            
            # Extract emails from results
            generated_emails = []
            
            # Handle campaign results
            if "campaign_results" in results:
                logger.debug("Processing campaign results: %s", results["campaign_results"])
                for campaign, result in results["campaign_results"].items():
                    logger.debug("Processing campaign %s: %s", campaign, result)
                    if result.get("status") == "campaign_executed":
                        campaign_emails = result.get("emails", [])
                        logger.debug("Found %d emails for campaign %s", len(campaign_emails), campaign)
                        generated_emails.extend(campaign_emails)
                    elif result.get("status") == "no_eligible_customers":
                        logger.debug("No eligible customers for campaign %s", campaign)
            
            # Handle follow-up results
            if "follow_up_results" in results:
                logger.debug("Processing follow-up results: %s", results["follow_up_results"])
                for campaign, result in results["follow_up_results"].items():
                    logger.debug("Processing follow-ups for campaign %s: %s", campaign, result)
                    if result.get("status") == "follow_up_executed":
                        follow_up_emails = result.get("emails", [])
                        logger.debug("Found %d follow-up emails for campaign %s", len(follow_up_emails), campaign)
                        generated_emails.extend(follow_up_emails)
                    elif result.get("status") == "no_follow_up_needed":
                        logger.debug("No follow-ups needed for campaign %s", campaign)
            
            # Update session state
            logger.debug("Total emails generated: %d", len(generated_emails))
            st.session_state["generated_emails"] = generated_emails
            st.session_state["last_run_time"] = datetime.now()
            
            # Show summary
            if generated_emails:
                st.success(f"✅ Generated {len(generated_emails)} test emails across all campaigns and follow-ups")
                return True
            else:
                st.warning("No test emails were generated. This could be because:")
                st.markdown("""
                - No eligible customers found for any campaign
                - No follow-ups needed at this time
                - Email limit reached
                """)
                return False
                
        except Exception as e:
            logger.error("Error in run_all_test: %s", str(e), exc_info=True)
            st.error(f"Error running test campaigns: {str(e)}")
            return False

# Initialize pipeline
try:
    pipeline = EmailAutomationPipeline(debug=True)
except Exception as e:
    st.error(f"Failed to initialize email automation pipeline: {str(e)}")
    st.stop()

# Convert selection to pipeline format
campaign_map = {
    "All Campaigns": "all",
    "New": "new",
    "Dormant": "dormant",
    "Level Up": "level_up"
}
selected_campaign = campaign_map[st.session_state["selected_campaign"]]

# Initialize generated_emails in session state if not present
if "generated_emails" not in st.session_state:
    st.session_state["generated_emails"] = []

# Create columns for buttons
if st.session_state.get("test_mode", True):
    # Test Mode UI
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🚀 Run All", use_container_width=True):
            run_all_test(pipeline, st.session_state["email_limit"])
    
    with col2:
        if st.button("📨 Run Campaigns", use_container_width=True):
            logger.debug(f"Running campaign '{selected_campaign}' with settings: test_mode={st.session_state['test_mode']}, email_limit={st.session_state['email_limit']}")
            with st.spinner("Running campaign..."):
                if selected_campaign == "all":
                    # If "All Campaigns" is selected, use run_all_test
                    run_all_test(pipeline, st.session_state["email_limit"])
                else:
                    # Run specific campaign
                    result = pipeline.run_campaigns(
                        campaign_name=selected_campaign,
                        test_mode=True,
                        email_limit=st.session_state["email_limit"]
                    )
                    
                    if result.get('status') == 'no_eligible_customers':
                        st.warning("No eligible customers found for this campaign.")
                    elif result.get('status') == 'campaign_executed':
                        st.success("Campaign executed successfully!")
                        st.write(f"Emails generated: {result.get('emails_sent', 0)}")
                        st.session_state['generated_emails'].extend(result.get('emails', []))
                    else:
                        st.error(f"Error running campaign: {result.get('error', 'Unknown error')}")
                    st.session_state["last_run_time"] = datetime.now()
    
    with col3:
        if st.button("📬 Run Follow-ups", use_container_width=True):
            logger.debug(f"Running follow-ups for campaign '{selected_campaign}' with settings: test_mode={st.session_state['test_mode']}, email_limit={st.session_state['email_limit']}")
            with st.spinner("Running follow-ups..."):
                if selected_campaign == "all":
                    # If "All Campaigns" is selected, run follow-ups for all campaigns
                    result = pipeline.run_follow_ups(
                        campaign_name=None,  # None means run for all campaigns
                        test_mode=True,
                        email_limit=st.session_state["email_limit"]
                    )
                else:
                    # Run follow-ups for specific campaign
                    result = pipeline.run_follow_ups(
                        campaign_name=selected_campaign,
                        test_mode=True,
                        email_limit=st.session_state["email_limit"]
                    )
                
                if result.get('status') == 'no_follow_up_needed':
                    st.warning("No follow-ups needed at this time.")
                elif result.get('status') == 'follow_up_executed':
                    st.success(f"Follow-ups generated successfully!")
                    st.write(f"Follow-up emails generated: {result.get('emails_sent', 0)}")
                    st.session_state['generated_emails'].extend(result.get('emails', []))
                else:
                    st.error(f"Error running follow-ups: {result.get('error', 'Unknown error')}")
                st.session_state["last_run_time"] = datetime.now()
else:
    # Production Mode UI - Single Run All button
    if st.button("🚀 Run All Campaigns & Follow-ups", use_container_width=True):
        run_all_production(pipeline, st.session_state["email_limit"])

# === Preview & Verification Section ===
if st.session_state.get("generated_emails"):
    st.subheader("📝 Email Preview & Verification")
    
    # Display each generated email
    for idx, email_data in enumerate(st.session_state["generated_emails"]):
        # Create a unique title that includes follow-up count if present
        title = f"Email {idx + 1}: {email_data['to']} - {email_data['subject']}"
        if 'follow_up_count' in email_data:
            title = f"Follow-up #{email_data['follow_up_count']} - {title}"
            
        with st.expander(title, expanded=False):
            # Display email details
            st.markdown("### Email Details")
            st.markdown(f"**To:** {email_data['to'] if not st.session_state['test_mode'] else 'Test Email'}")
            st.markdown(f"**Subject:** {email_data['subject']}")
            st.markdown(f"**Template:** {email_data.get('template', 'N/A')}")
            if 'follow_up_count' in email_data:
                st.markdown(f"**Follow-up #:** {email_data['follow_up_count']}")
            if 'campaign' in email_data:
                st.markdown(f"**Campaign:** {email_data['campaign'].title()}")
            
            # Email content editor
            st.markdown("### Email Content")
            edited_content = st.text_area(
                "Edit email content",
                value=email_data['body'],
                height=400,
                key=f"email_editor_{idx}"
            )
            
            # Approval and send
            col1, col2 = st.columns(2)
            with col1:
                if st.button("✅ Approve & Send", key=f"send_{idx}", use_container_width=True):
                    try:
                        # Show immediate feedback
                        st.toast("📧 Sending email... Please check your inbox shortly!", icon="📧")
                        
                        # Send the edited email
                        success = pipeline.smtp_client.send_email(
                            email_data['to'] if not st.session_state['test_mode'] else st.session_state.get('test_email'),
                            email_data['subject'],
                            edited_content,
                            test_mode=st.session_state['test_mode']
                        )
                        
                        if success:
                            # Update customer history and follow-up sequence if needed
                            if 'follow_up_count' in email_data:
                                # This is a follow-up email
                                pipeline.customer_manager.update_follow_up(
                                    email_data['to'],
                                    email_data['template']
                                )
                            else:
                                # This is a regular campaign email
                                pipeline.customer_manager.update_email_history(
                                    email_data['to'],
                                    email_data.get('campaign', 'unknown'),
                                    email_data.get('template', 'unknown')
                                )
                            
                            # Remove sent email from list
                            st.session_state["generated_emails"].pop(idx)
                            # Wait before rerunning to ensure toast is seen
                            time.sleep(1)
                            st.rerun()
                        else:
                            st.toast("❌ Failed to send email", icon="❌")
                    except Exception as e:
                        st.toast(f"❌ Error sending email: {str(e)}", icon="❌")
            
            with col2:
                if st.button("🗑️ Remove", key=f"remove_{idx}", use_container_width=True):
                    st.toast("🗑️ Email removed from preview", icon="🗑️")
                    st.session_state["generated_emails"].pop(idx)
                    # Wait before rerunning to ensure toast is seen
                    time.sleep(1)
                    st.rerun()
else:
    st.info("Run a campaign or follow-up operation to generate emails for preview")

# === Results Display ===
if st.session_state.get("last_run_time"):
    st.header("📊 Results")
    st.caption(f"Last run: {st.session_state.last_run_time.strftime('%Y-%m-%d %H:%M:%S')}")
    st.caption(f"Generated emails: {len(st.session_state.get('generated_emails', []))}")

# === Debug Information ===
with st.expander("🔍 Debug Information", expanded=False):
    st.subheader("Current Settings")
    st.json({
        "test_mode": st.session_state.get("test_mode"),
        "email_limit": st.session_state.get("email_limit"),
        "selected_campaign": st.session_state.get("selected_campaign")
    })
