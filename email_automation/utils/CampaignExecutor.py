import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

from utils.path_manager import path_manager
from email_automation.utils.CustomerDataManager import CustomerDataManager
from email_automation.utils.EmailTemplate import EmailTemplate
from email_automation.clients.SMTPClient import SMTPClient

class CampaignExecutor:
    """
    Executes email campaigns by:
    1. Getting eligible customers
    2. Generating personalized emails
    3. Sending emails via SMTP
    """
    
    def __init__(self, debug: bool = False):
        """
        Initialize the campaign executor.
        
        Args:
            debug: Enable debug logging
        """
        self.debug = debug
        
        # Setup logging
        if debug:
            logging.basicConfig(
                level=logging.DEBUG,
                format='%(asctime)s - [%(filename)s] - %(levelname)s - %(message)s'
            )
            self.logger = logging.getLogger(__name__)
            #self.logger.debug("[CampaignExecutor] Debug mode enabled")
            
        # Initialize components
        self.customer_manager = CustomerDataManager(debug=debug)
        self.smtp_client = SMTPClient(disable_delay=True)  # Disable delay for testing
        self.template_handler = None  # Will be initialized per campaign
        
        # Load automation config
        self.automation_config = self._load_automation_config()
        
    def _load_automation_config(self) -> Dict:
        """Load automation configuration from config file."""
        config_path = path_manager.get_email_automation_path("config", "automation_config.json")
        if not config_path.exists():
            raise FileNotFoundError(f"Automation config not found: {config_path}")
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
            
    def get_eligible_customers(self, campaign_name: str) -> List[Dict]:
        """
        Get customers eligible for a specific campaign.
        
        Args:
            campaign_name: Name of campaign to check eligibility for
            
        Returns:
            List of eligible customers
        """
        if self.debug:
            self.logger.debug(f"Getting eligible customers for {campaign_name} campaign")
            
        customers = self.customer_manager.customer_info['customers']
        eligible_customers = []
        
        for customer in customers:
            if self._is_eligible_for_campaign(customer, campaign_name):
                eligible_customers.append(customer)
                
        if self.debug:
            self.logger.debug(f"Found {len(eligible_customers)} eligible customers")
            
        return eligible_customers
        
    def _is_eligible_for_campaign(self, customer: Dict, campaign_name: str) -> bool:
        """
        Check if a customer is eligible for a specific campaign.
        
        Args:
            customer: Customer data
            campaign_name: Name of campaign to check
            
        Returns:
            True if customer is eligible
        """
        # Get campaign config
        campaign_config = self.automation_config['campaigns'][campaign_name]
        
        # Check cooldown period
        last_email = customer.get('last_email_date')
        if last_email:
            try:
                # Handle both date formats
                try:
                    last_date = datetime.strptime(last_email, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    last_date = datetime.strptime(last_email, "%Y-%m-%d")
                    
                days_since = (datetime.now() - last_date).days
                if days_since < campaign_config['cooldown_days']:
                    return False
            except Exception as e:
                if self.debug:
                    self.logger.error(f"Error checking cooldown period: {e}")
                return False
                
        # Campaign-specific eligibility checks
        if campaign_name == 'new':
            # New customers who haven't received a welcome email
            return not customer.get('has_received_welcome')
            
        elif campaign_name == 'dormant':
            # Customers who haven't ordered in X days
            last_order = customer.get('lastOrderDate')
            if not last_order:
                return False
            try:
                # Handle both date formats
                try:
                    last_date = datetime.strptime(last_order, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    last_date = datetime.strptime(last_order, "%Y-%m-%d")
                    
                days_since = (datetime.now() - last_date).days
                return days_since >= campaign_config['dormant_period_days']
            except Exception as e:
                if self.debug:
                    self.logger.error(f"Error checking dormant period: {e}")
                return False
                
        elif campaign_name == 'level_up':
            # Customers close to next discount level
            amount_to_next = customer.get('amountToNextDiscountLevel')
            if amount_to_next is None:
                amount_to_next = 500.0  # Default value when null
            else:
                amount_to_next = float(amount_to_next)
            return amount_to_next <= campaign_config['amount_to_next_level_threshold']
            
        return False
        
    def execute_campaign(self, campaign_name, test_mode=False, email_limit=None):
        """
        Execute a campaign by getting eligible customers and sending emails.
        
        Args:
            campaign_name (str): Name of the campaign to execute
            test_mode (bool): If True, send to test email instead of actual customers
            email_limit (int): Maximum number of emails to send (None for no limit)
            
        Returns:
            dict: Results of the campaign execution
        """
        self.logger.info(f"Executing campaign: {campaign_name}")
        
        # Get eligible customers
        eligible_customers = self.get_eligible_customers(campaign_name)
        
        if not eligible_customers:
            self.logger.info(f"No eligible customers found for {campaign_name} campaign. This could be because:")
            self.logger.info("1. No customers meet the campaign criteria")
            self.logger.info("2. All eligible customers are in cooldown period")
            self.logger.info("3. All eligible customers have reached their email limit")
            return {"status": "no_eligible_customers", "message": "No customers met the eligibility criteria for this campaign"}
            
        # Apply email limit if specified
        if email_limit:
            eligible_customers = eligible_customers[:email_limit]
        
        # Initialize template handler for this campaign
        self.template_handler = EmailTemplate(campaign_name)
        
        # Send emails
        emails_sent = 0
        failed_emails = []
        generated_emails = []
        
        for customer in eligible_customers:
            try:
                # Generate email
                template_name = self.template_handler.select_intro_template(customer)
                template_data = self.template_handler.prepare_template_data(customer)
                email = self.template_handler.generate_email(template_name, template_data)
                
                if not email or not email.get('body'):
                    self.logger.error(f"Failed to generate email content for {customer['email']}")
                    failed_emails.append(customer['email'])
                    continue
                
                # Store generated email for preview
                generated_emails.append({
                    'to': customer['email'],
                    'subject': email['subject'],
                    'body': email['body'],
                    'template': template_name,
                    'campaign': campaign_name
                })
                
                # Send email
                if test_mode:
                    # Use sender's email from SMTP config as test recipient
                    recipient = self.smtp_client.config['sender']['email']
                    if not recipient:
                        self.logger.error("Sender email not configured in SMTP config")
                        failed_emails.append(customer['email'])
                        continue
                else:
                    recipient = customer['email']
                    
                try:
                    success = self.smtp_client.send_email(
                        recipient,
                        email['subject'],
                        email['body']
                    )
                    
                    if success:
                        emails_sent += 1
                        # Update customer's email history
                        self.customer_manager.update_email_history(
                            customer['email'],
                            campaign_name,
                            template_name
                        )
                    else:
                        self.logger.error(f"Failed to send email to {customer['email']}")
                        failed_emails.append(customer['email'])
                except Exception as e:
                    self.logger.error(f"Error sending email to {customer['email']}: {str(e)}")
                    failed_emails.append(customer['email'])
                
            except Exception as e:
                self.logger.error(f"Error processing customer {customer['email']}: {str(e)}")
                failed_emails.append(customer['email'])
                continue
        
        return {
            'status': 'campaign_executed',
            'total_eligible': len(eligible_customers),
            'emails_sent': len(generated_emails),  # Count of successfully generated emails
            'failed_emails': failed_emails,
            'email_limit': email_limit,
            'emails': generated_emails
        }

if __name__ == "__main__":
    # Test the campaign executor
    executor = CampaignExecutor(debug=True)
    
    # Test each campaign type
    for campaign in ['new', 'dormant', 'level_up']:
        print(f"\n🧪 Testing {campaign} campaign...")
        result = executor.execute_campaign(campaign, test_mode=True)
        print(f"Result: {result['status']}")
        if result['status'] == 'campaign_executed':
            print(f"✅ Sent {result['emails_sent']} emails out of {result['total_eligible']} eligible customers!")
        else:
            print(f"❌ No eligible customers: {result['status']}") 