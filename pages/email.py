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
from email_automation.utils.CustomerResponseManager import CustomerResponseManager
from email_automation.utils.CustomerDataManager import CustomerDataManager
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

# Initialize components
try:
    pipeline = EmailAutomationPipeline(debug=True)
    response_manager = CustomerResponseManager(debug=True)
    customer_manager = CustomerDataManager(debug=True)
except Exception as e:
    st.error(f"Failed to initialize components: {str(e)}")
    st.stop()

# Initialize session state variables
if "selected_campaign" not in st.session_state:
    st.session_state["selected_campaign"] = "All Campaigns"
if "generated_emails" not in st.session_state:
    st.session_state["generated_emails"] = []
if "test_mode" not in st.session_state:
    st.session_state["test_mode"] = True
if "email_limit" not in st.session_state:
    st.session_state["email_limit"] = 5

# Add session state toggles for open/close of each list
if 'show_recent_responses' not in st.session_state:
    st.session_state['show_recent_responses'] = False
if 'show_excluded_customers' not in st.session_state:
    st.session_state['show_excluded_customers'] = False
if 'show_history_email' not in st.session_state:
    st.session_state['show_history_email'] = None

# Convert selection to pipeline format
campaign_map = {
    "All Campaigns": "all",
    "New": "new",
    "Dormant": "dormant",
    "Level Up": "level_up"
}
selected_campaign = campaign_map[st.session_state["selected_campaign"]]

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
                    if result.get("status") == "follow_up_executed":
                        follow_up_emails = result.get("emails", [])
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

st.title("📧 Email Automation")

# === Settings ===
with st.expander("⚙️ Settings", expanded=False):
    # Create tabs
    email_tab, template_tab, automation_tab = st.tabs([
        "📧 Email Settings", 
        "📝 Templates", 
        "⚙️ Automation Settings"
    ])
    
    # Load existing configurations
    try:
        campaign_config_path = path_manager.get_email_automation_path("config", "campaign_config.json")
        automation_config_path = path_manager.get_email_automation_path("config", "automation_config.json")
        
        with open(campaign_config_path, 'r', encoding='utf-8') as f:
            campaign_config = json.load(f)
        
        with open(automation_config_path, 'r', encoding='utf-8') as f:
            automation_config = json.load(f)
    except Exception as e:
        st.error(f"Error loading configurations: {str(e)}")
        campaign_config = {}
        automation_config = {}
    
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
        
        # Campaign selection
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
        
        st.markdown("---")
        
        # Contact Information
        st.subheader("Contact Information")
        col1, col2, col3 = st.columns(3)
        with col1:
            contact_name = st.text_input(
                "Support Team Name",
                value=campaign_config.get("contact_info", {}).get("name", "Advocare Support Team"),
                help="Name of the support team that will appear in emails"
            )
        with col2:
            contact_email = st.text_input(
                "Support Email",
                value=campaign_config.get("contact_info", {}).get("email", "support@advocare.com"),
                help="Email address for customer support"
            )
        with col3:
            contact_phone = st.text_input(
                "Support Phone",
                value=campaign_config.get("contact_info", {}).get("phone", "1-800-ADVOCARE"),
                help="Phone number for customer support"
            )
        
        # Save Email Settings
        if st.button("💾 Save Email Settings", key="save_email_settings"):
            try:
                # Update campaign config with new contact info
                if "contact_info" not in campaign_config:
                    campaign_config["contact_info"] = {}
                
                campaign_config["contact_info"].update({
                    "name": contact_name,
                    "email": contact_email,
                    "phone": contact_phone
                })
                
                # Save to file
                with open(campaign_config_path, 'w', encoding='utf-8') as f:
                    json.dump(campaign_config, f, indent=2)
                
                st.success("✅ Email settings saved successfully!")
            except Exception as e:
                st.error(f"❌ Error saving email settings: {str(e)}")
    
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
    
    # Automation Settings Tab
    with automation_tab:
        st.subheader("Global Settings")
        
        # Global Settings
        col1, col2 = st.columns(2)
        with col1:
            min_days = st.number_input(
                "Minimum Days Between Emails",
                min_value=1,
                max_value=90,
                value=automation_config.get("global_settings", {}).get("min_days_between_emails", 30),
                help="Minimum number of days that must pass before sending another email to the same customer"
            )
        
        with col2:
            max_emails = st.number_input(
                "Maximum Emails Per Month",
                min_value=1,
                max_value=10,
                value=automation_config.get("global_settings", {}).get("max_emails_per_month", 3),
                help="Maximum number of emails a customer can receive in a month"
            )
        
        # Campaign Priority
        st.subheader("Campaign Priority")
        
        # Get existing priority or default
        existing_priority = automation_config.get("global_settings", {}).get("campaign_priority", ["level_up", "dormant", "new"])
        
        # Create three columns for priority selection
        col1, col2, col3 = st.columns(3)
        with col1:
            first_priority = st.selectbox(
                "1st Priority",
                options=["level_up", "dormant", "new"],
                index=["level_up", "dormant", "new"].index(existing_priority[0]),
                help="Highest priority campaign"
            )
        with col2:
            # Filter out the first priority from options
            second_options = [opt for opt in ["level_up", "dormant", "new"] if opt != first_priority]
            second_priority = st.selectbox(
                "2nd Priority",
                options=second_options,
                index=second_options.index(existing_priority[1]),
                help="Second priority campaign"
            )
        with col3:
            # Filter out first and second priorities from options
            third_options = [opt for opt in ["level_up", "dormant", "new"] if opt not in [first_priority, second_priority]]
            third_priority = st.selectbox(
                "3rd Priority",
                options=third_options,
                index=third_options.index(existing_priority[2]),
                help="Third priority campaign"
            )
        
        campaign_priority = [first_priority, second_priority, third_priority]
        
        st.markdown("---")
        
        # Campaign Settings
        st.subheader("Campaign Settings")
        
        # Campaign Type Selection
        campaign_type = st.selectbox(
            "Select Campaign Type to Configure",
            options=["", "new", "dormant", "level_up"],
            format_func=lambda x: x.replace("_", " ").title() if x else "Select a campaign type...",
            help="Choose which campaign settings to configure"
        )
        
        if campaign_type:  # Only show campaign settings if a type is selected
            # Get existing campaign settings
            campaign_settings = campaign_config.get("campaigns", {}).get(campaign_type, {})
            
            # Dynamic Campaign Settings
            if campaign_type == "new":
                st.markdown("### New Customer Campaign")
                col1, col2 = st.columns(2)
                with col1:
                    new_cooldown = st.number_input(
                        "Cooldown Period (days)",
                        min_value=1,
                        max_value=90,
                        value=campaign_settings.get("cooldown_days", 45),
                        key="new_cooldown_campaign",
                        help="Days to wait before sending another email to a new customer"
                    )
                
                st.markdown("#### Follow-up Sequence")
                new_follow_ups = []
                existing_follow_ups = campaign_settings.get("follow_up_sequence", [
                    {"day": 0, "template": "intro_email"},
                    {"day": 3, "template": "follow_up_1"},
                    {"day": 7, "template": "follow_up_2"},
                    {"day": 14, "template": "final_follow_up"}
                ])
                
                for i in range(4):  # 4 follow-ups for new customers
                    col1, col2 = st.columns(2)
                    with col1:
                        day = st.number_input(
                            f"Day {i+1}",
                            min_value=0,
                            max_value=30,
                            value=existing_follow_ups[i]["day"] if i < len(existing_follow_ups) else [0, 3, 7, 14][i],
                            key=f"new_day_{i}_campaign",
                            help=f"Day {i+1} of the follow-up sequence"
                        )
                    with col2:
                        template = st.selectbox(
                            f"Template {i+1}",
                            options=["intro_email", "follow_up_1", "follow_up_2", "final_follow_up"],
                            index=["intro_email", "follow_up_1", "follow_up_2", "final_follow_up"].index(
                                existing_follow_ups[i]["template"] if i < len(existing_follow_ups) else ["intro_email", "follow_up_1", "follow_up_2", "final_follow_up"][i]
                            ),
                            key=f"new_template_{i}_campaign",
                            help=f"Template to use for follow-up {i+1}"
                        )
                    new_follow_ups.append({"day": day, "template": template})
            
            elif campaign_type == "dormant":
                st.markdown("### Dormant Customer Campaign")
                col1, col2, col3 = st.columns(3)
                with col1:
                    dormant_cooldown = st.number_input(
                        "Cooldown Period (days)",
                        min_value=1,
                        max_value=90,
                        value=campaign_settings.get("cooldown_days", 60),
                        key="dormant_cooldown_campaign",
                        help="Days to wait before sending another email to a dormant customer"
                    )
                with col2:
                    dormant_period = st.number_input(
                        "Dormant Period (days)",
                        min_value=30,
                        max_value=365,
                        value=campaign_settings.get("dormant_period_days", 90),
                        key="dormant_period_campaign",
                        help="Number of days without activity to consider a customer dormant"
                    )
                
                st.markdown("#### Follow-up Sequence")
                dormant_follow_ups = []
                existing_follow_ups = campaign_settings.get("follow_up_sequence", [
                    {"day": 0, "template": "intro_email"},
                    {"day": 5, "template": "follow_up_1"},
                    {"day": 12, "template": "follow_up_2"}
                ])
                
                for i in range(3):  # 3 follow-ups for dormant customers
                    col1, col2 = st.columns(2)
                    with col1:
                        day = st.number_input(
                            f"Day {i+1}",
                            min_value=0,
                            max_value=30,
                            value=existing_follow_ups[i]["day"] if i < len(existing_follow_ups) else [0, 5, 12][i],
                            key=f"dormant_day_{i}_campaign",
                            help=f"Day {i+1} of the follow-up sequence"
                        )
                    with col2:
                        template = st.selectbox(
                            f"Template {i+1}",
                            options=["intro_email", "follow_up_1", "follow_up_2"],
                            index=["intro_email", "follow_up_1", "follow_up_2"].index(
                                existing_follow_ups[i]["template"] if i < len(existing_follow_ups) else ["intro_email", "follow_up_1", "follow_up_2"][i]
                            ),
                            key=f"dormant_template_{i}_campaign",
                            help=f"Template to use for follow-up {i+1}"
                        )
                    dormant_follow_ups.append({"day": day, "template": template})
            
            else:  # level_up
                st.markdown("### Level Up Campaign")
                col1, col2 = st.columns(2)
                with col1:
                    level_up_cooldown = st.number_input(
                        "Cooldown Period (days)",
                        min_value=1,
                        max_value=90,
                        value=campaign_settings.get("cooldown_days", 30),
                        key="level_up_cooldown_campaign",
                        help="Days to wait before sending another email to a level up customer"
                    )
                with col2:
                    level_up_threshold = st.number_input(
                        "Amount to Next Level Threshold ($)",
                        min_value=0,
                        max_value=1000,
                        value=campaign_settings.get("amount_to_next_level_threshold", 450),
                        key="level_up_threshold_campaign",
                        help="Amount needed to reach next discount level"
                    )
                
                st.markdown("#### Follow-up Sequence")
                level_up_follow_ups = []
                existing_follow_ups = campaign_settings.get("follow_up_sequence", [
                    {"day": 0, "template": "intro_email"},
                    {"day": 4, "template": "follow_up_1"},
                    {"day": 8, "template": "follow_up_2"}
                ])
                
                for i in range(3):  # 3 follow-ups for level up customers
                    col1, col2 = st.columns(2)
                    with col1:
                        day = st.number_input(
                            f"Day {i+1}",
                            min_value=0,
                            max_value=30,
                            value=existing_follow_ups[i]["day"] if i < len(existing_follow_ups) else [0, 4, 8][i],
                            key=f"level_up_day_{i}_campaign",
                            help=f"Day {i+1} of the follow-up sequence"
                        )
                    with col2:
                        template = st.selectbox(
                            f"Template {i+1}",
                            options=["intro_email", "follow_up_1", "follow_up_2"],
                            index=["intro_email", "follow_up_1", "follow_up_2"].index(
                                existing_follow_ups[i]["template"] if i < len(existing_follow_ups) else ["intro_email", "follow_up_1", "follow_up_2"][i]
                            ),
                            key=f"level_up_template_{i}_campaign",
                            help=f"Template to use for follow-up {i+1}"
                        )
                    level_up_follow_ups.append({"day": day, "template": template})
        
        # Save Automation Settings
        if st.button("💾 Save Automation Settings", key="save_automation_settings"):
            try:
                # Update automation config
                if "global_settings" not in automation_config:
                    automation_config["global_settings"] = {}
                
                automation_config["global_settings"].update({
                    "min_days_between_emails": min_days,
                    "max_emails_per_month": max_emails,
                    "campaign_priority": campaign_priority
                })
                
                # Update campaign config if a campaign type was selected
                if campaign_type:
                    if "campaigns" not in campaign_config:
                        campaign_config["campaigns"] = {}
                    
                    # Initialize campaign settings based on type
                    campaign_settings = {}
                    
                    if campaign_type == "new":
                        campaign_settings = {
                            "cooldown_days": new_cooldown,
                            "follow_up_sequence": new_follow_ups
                        }
                    elif campaign_type == "dormant":
                        campaign_settings = {
                            "cooldown_days": dormant_cooldown,
                            "dormant_period_days": dormant_period,
                            "follow_up_sequence": dormant_follow_ups
                        }
                    elif campaign_type == "level_up":
                        campaign_settings = {
                            "cooldown_days": level_up_cooldown,
                            "amount_to_next_level_threshold": level_up_threshold,
                            "follow_up_sequence": level_up_follow_ups
                        }
                    
                    # Update both configs with the new campaign settings
                    campaign_config["campaigns"][campaign_type] = campaign_settings
                    automation_config["campaigns"][campaign_type] = campaign_settings
                
                # Save both configs
                with open(automation_config_path, 'w', encoding='utf-8') as f:
                    json.dump(automation_config, f, indent=2)
                
                with open(campaign_config_path, 'w', encoding='utf-8') as f:
                    json.dump(campaign_config, f, indent=2)
                
                st.success("✅ Automation settings saved successfully!")
                
                # Force a rerun to reflect the changes
                st.rerun()
            except Exception as e:
                st.error(f"❌ Error saving automation settings: {str(e)}")

# === Operations Section ===
with st.expander("🛠 Run Operations", expanded=True):
    st.subheader("🛠 Run Operations")

    # Create columns for buttons based on test mode
    if st.session_state.get("test_mode", True):
        # Test Mode UI
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("🚀 Run All", use_container_width=True):
                success = run_all_test(pipeline, st.session_state["email_limit"])
                if success:
                    st.session_state["last_run_time"] = datetime.now()
        
        with col2:
            if st.button("📨 Run Campaigns", use_container_width=True):
                logger.debug(f"Running campaign '{selected_campaign}' with settings: test_mode={st.session_state['test_mode']}, email_limit={st.session_state['email_limit']}")
                with st.spinner("Running campaign..."):
                    if selected_campaign == "all":
                        # If "All Campaigns" is selected, run each campaign individually
                        results = {}
                        for campaign in ['new', 'dormant', 'level_up']:
                            result = pipeline.run_campaigns(
                                campaign_name=campaign,
                                test_mode=True,
                                email_limit=st.session_state["email_limit"]
                            )
                            results[campaign] = result
                            
                            if result.get('status') == 'campaign_executed':
                                st.success(f"{campaign.title()} campaign executed successfully!")
                                st.write(f"Emails generated: {result.get('emails_sent', 0)}")
                                st.session_state['generated_emails'].extend(result.get('emails', []))
                            elif result.get('status') == 'no_eligible_customers':
                                st.warning(f"No eligible customers found for {campaign} campaign.")
                            else:
                                st.error(f"Error running {campaign} campaign: {result.get('error', 'Unknown error')}")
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
                        # If "All Campaigns" is selected, run follow-ups for each campaign individually
                        results = {}
                        for campaign in ['new', 'dormant', 'level_up']:
                            result = pipeline.run_follow_ups(
                                campaign_name=campaign,
                                test_mode=True,
                                email_limit=st.session_state["email_limit"]
                            )
                            results[campaign] = result
                            
                            if result.get('status') == 'follow_up_executed':
                                st.success(f"{campaign.title()} follow-ups generated successfully!")
                                st.write(f"Follow-up emails generated: {result.get('emails_sent', 0)}")
                                st.session_state['generated_emails'].extend(result.get('emails', []))
                            elif result.get('status') == 'no_follow_up_needed':
                                st.warning(f"No follow-ups needed for {campaign} campaign.")
                            else:
                                st.error(f"Error running {campaign} follow-ups: {result.get('error', 'Unknown error')}")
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
            success = run_all_production(pipeline, st.session_state["email_limit"])
            if success:
                st.session_state["last_run_time"] = datetime.now()

    # Show info message if no emails generated
    if not st.session_state.get("generated_emails"):
        st.info("Run a campaign or follow-up operation to generate emails for preview")

# === Response Management Section ===
with st.expander("👥 Response Management", expanded=True):
    st.subheader("👥 Response Management")

    # Add fuzzy search functionality at the top
    st.markdown("### Search Customers")

    # Get all customers for the dropdown
    customers = customer_manager.customer_info.get('customers', [])

    # Create a searchable dropdown with customer options
    customer_options = {
        f"{c.get('fullName', 'Unknown')} ({c.get('email', 'No email')})": c
        for c in customers
    }

    # Add a search box that filters the dropdown
    search_query = st.text_input("Type to search customers...", key="customer_search")

    # Filter options based on search query
    if search_query:
        filtered_options = {
            k: v for k, v in customer_options.items()
            if search_query.lower() in k.lower()
        }
    else:
        filtered_options = customer_options

    # Show dropdown with filtered options
    selected_customer_display = st.selectbox(
        "Select Customer",
        options=["Select a customer..."] + list(filtered_options.keys()),
        key="customer_select"
    )

    if selected_customer_display and selected_customer_display != "Select a customer...":
        selected_customer = filtered_options[selected_customer_display]
        
        # Display customer details and response management
        st.markdown("### Customer Details")
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown(f"**Name:** {selected_customer.get('fullName', 'Unknown')}")
            st.markdown(f"**Email:** {selected_customer.get('email', 'No email')}")
            st.markdown(f"**Customer Type:** {selected_customer.get('customerType', 'Unknown')}")
        
        with col2:
            st.markdown(f"**Total Orders:** {selected_customer.get('total_orders', 0)}")
            st.markdown(f"**Last Order:** {selected_customer.get('lastOrderDate', 'Never')}")
            st.markdown(f"**Amount to Next Level:** ${selected_customer.get('amountToNextDiscountLevel', 0)}")
        
        # Response management section
        st.markdown("### Response Management")
        
        # Get current response status
        current_response = response_manager.get_customer_history(selected_customer['email'])
        is_excluded = response_manager.is_customer_excluded(selected_customer['email'])
        
        # Display current status
        st.markdown(f"**Current Status:** {'Excluded' if is_excluded else 'Active'}")
        
        if current_response:
            st.markdown("**Last Response:**")
            st.markdown(f"- Date: {current_response['last_response_date']}")
            st.markdown(f"- Campaign: {current_response['responded_to_campaign']}")
            if current_response.get('notes'):
                st.markdown(f"- Notes: {current_response['notes']}")
        
        # Action buttons
        col1, col2 = st.columns(2)
        
        with col1:
            if is_excluded:
                if st.button("Resume Emails", key="resume_selected"):
                    if response_manager.resume_customer(selected_customer['email']):
                        st.success("Customer resumed successfully!")
                        st.rerun()
            else:
                if st.button("Exclude", key="exclude_selected"):
                    if response_manager.exclude_customer(
                        selected_customer['email'],
                        "Manual exclusion",
                        current_response.get('responded_to_campaign', 'unknown') if current_response else 'unknown'
                    ):
                        st.success("Customer excluded successfully!")
                        st.rerun()
        
        with col2:
            # Mark as responded section
            st.markdown("**Mark as Responded**")
            campaign = st.selectbox(
                "Select Campaign",
                options=['new', 'dormant', 'level_up'],
                key="response_campaign"
            )
            notes = st.text_input("Response Notes", key="response_notes")
            
            if st.button("Mark Responded", key="mark_responded"):
                if response_manager.mark_customer_responded(
                    selected_customer['email'],
                    campaign,
                    notes
                ):
                    st.success("Customer marked as responded!")
                    st.rerun()
        
        # Re-engagement settings
        st.markdown("### Re-engagement Settings")
        col1, col2 = st.columns(2)
        with col1:
            reengage_days = st.number_input(
                "Re-engage after (days)",
                min_value=1,
                max_value=365,
                value=30,
                key="reengage_days"
            )
        with col2:
            reengage_campaign = st.selectbox(
                "Re-engagement Campaign",
                options=['new', 'dormant', 'level_up'],
                key="reengage_campaign"
            )
        
        if st.button("Set Re-engagement", key="set_reengage"):
            if response_manager.set_reengagement(
                selected_customer['email'],
                reengage_days,
                reengage_campaign
            ):
                st.success(f"Customer will be re-engaged after {reengage_days} days with {reengage_campaign} campaign!")
                st.rerun()
        
        # Show history if available
        if current_response and current_response.get('campaign_history'):
            st.markdown("### Campaign History")
            for entry in current_response['campaign_history']:
                st.markdown(f"- {entry['response_date']}: {entry['action_taken']} ({entry['campaign']})")

    # Add a divider
    st.markdown("---")

    # Add custom CSS for scrollable columns
    st.markdown(
        """
        <style>
        .scrollable-col {
            max-height: 350px;
            overflow-y: auto;
            padding-right: 8px;
        }
        .close-btn {
            float: right;
            margin-top: -10px;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    # Create two columns for different views
    col1, col2 = st.columns(2)

    def open_recent_responses():
        st.session_state['show_recent_responses'] = True

    def close_recent_responses():
        st.session_state['show_recent_responses'] = False
        st.session_state['show_history_email'] = None

    def open_excluded_customers():
        st.session_state['show_excluded_customers'] = True

    def close_excluded_customers():
        st.session_state['show_excluded_customers'] = False

    with col1:
        st.markdown("### Recent Responses")
        responses = response_manager.get_all_responses()
        
        if responses:
            if not st.session_state['show_recent_responses']:
                st.button("View Recent Responses", key="view_responses", on_click=open_recent_responses)
            else:
                st.button("Close", key="close_responses", on_click=close_recent_responses)
                with st.container():
                    st.markdown('<div class="scrollable-col">', unsafe_allow_html=True)
                    # Convert to list for easier display
                    response_list = [
                        {
                            "email": email,
                            "last_response": data["last_response_date"],
                            "campaign": data["responded_to_campaign"],
                            "excluded": data["excluded_from_emails"],
                            "notes": data.get("notes", "")
                        }
                        for email, data in responses.items()
                    ]
                    response_list.sort(key=lambda x: x["last_response"], reverse=True)
                    for response in response_list:
                        st.markdown(f"""
                        **{response['email']}** - {response['last_response']}  
                        Campaign: {response['campaign'].title()}  
                        Status: {'Excluded' if response['excluded'] else 'Active'}  
                        {f"Notes: {response['notes']}" if response['notes'] else ""}
                        """)
                        c1, c2 = st.columns(2)
                        with c1:
                            if response['excluded']:
                                if st.button("Resume Emails", key=f"resume_{response['email']}"):
                                    if response_manager.resume_customer(response['email']):
                                        st.success("Customer resumed successfully!")
                                        st.rerun()
                            elif not response['excluded']:
                                if st.button("Exclude", key=f"exclude_{response['email']}"):
                                    if response_manager.exclude_customer(
                                        response['email'],
                                        "Manual exclusion",
                                        response['campaign']
                                    ):
                                        st.success("Customer excluded successfully!")
                                        st.rerun()
                        with c2:
                            if st.button("View History", key=f"history_{response['email']}"):
                                if st.session_state['show_history_email'] == response['email']:
                                    st.session_state['show_history_email'] = None
                                else:
                                    st.session_state['show_history_email'] = response['email']
                        # Inline history display
                        if st.session_state['show_history_email'] == response['email']:
                            history = response_manager.get_customer_history(response['email'])
                            if history and history.get("campaign_history"):
                                st.markdown("**Campaign History:**")
                                for entry in history["campaign_history"]:
                                    st.markdown(f"- {entry['response_date']}: {entry['action_taken']} ({entry['campaign']})")
                            else:
                                st.info("No campaign history for this customer.")
                        st.markdown("---")
                    st.markdown('</div>', unsafe_allow_html=True)
        else:
            st.info("No customer responses recorded yet.")

    with col2:
        st.markdown("### Excluded Customers")
        excluded = response_manager.get_all_excluded_customers()
        
        if not st.session_state['show_excluded_customers']:
            st.button("View Excluded Customers", key="view_excluded", on_click=open_excluded_customers)
        else:
            st.button("Close", key="close_excluded", on_click=close_excluded_customers)
            with st.container():
                st.markdown('<div class="scrollable-col">', unsafe_allow_html=True)
                if excluded:
                    excluded_list = [
                        {
                            "email": email,
                            "exclusion_date": data["exclusion_date"],
                            "reason": data["exclusion_reason"],
                            "campaign": data["campaign_at_exclusion"],
                            "resume_date": data.get("can_resume_date", "Indefinite")
                        }
                        for email, data in excluded.items()
                    ]
                    excluded_list.sort(key=lambda x: x["exclusion_date"], reverse=True)
                    for customer in excluded_list:
                        st.markdown(f"""
                        **{customer['email']}** - {customer['exclusion_date']}  
                        Campaign: {customer['campaign'].title()}  
                        Reason: {customer['reason']}  
                        Resume Date: {customer['resume_date']}
                        """)
                        if st.button("Resume Emails", key=f"resume_excluded_{customer['email']}"):
                            if response_manager.resume_customer(customer['email']):
                                st.success("Customer resumed successfully!")
                                st.rerun()
                        st.markdown("---")
                else:
                    st.info("No excluded customers.")
                st.markdown('</div>', unsafe_allow_html=True)

# === Preview & Verification Section ===
if st.session_state.get("generated_emails"):
    st.markdown("---")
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
            
            # Response management section
            st.markdown("### Response Management")
            col1, col2, col3 = st.columns(3)
            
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
                    
            with col3:
                if st.button("📝 Mark Responded", key=f"responded_{idx}", use_container_width=True):
                    # Add a text input for notes
                    notes = st.text_input("Response Notes", key=f"notes_{idx}")
                    if st.button("Confirm Response", key=f"confirm_response_{idx}"):
                        if response_manager.mark_customer_responded(
                            email_data['to'],
                            email_data.get('campaign', 'unknown'),
                            notes
                        ):
                            st.success("Customer marked as responded!")
                            # Remove the email from preview
                            st.session_state["generated_emails"].pop(idx)
                            time.sleep(1)
                            st.rerun()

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
