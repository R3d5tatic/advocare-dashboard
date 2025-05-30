import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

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
    
    def __init__(self, base_dir: Path = None, debug: bool = False):
        """
        Initialize the campaign executor.
        
        Args:
            base_dir: Base path to project root
            debug: Enable debug logging
        """
        if base_dir is None:
            base_dir = Path.cwd()
            
        self.base_dir = base_dir
        self.debug = debug
        
        # Setup logging
        if debug:
            logging.basicConfig(
                level=logging.DEBUG,
                format='%(asctime)s - %(levelname)s - %(message)s'
            )
            self.logger = logging.getLogger(__name__)
            self.logger.debug("Debug mode enabled")
            
        # Initialize components
        self.customer_manager = CustomerDataManager(base_dir=base_dir, debug=debug)
        self.smtp_client = SMTPClient(disable_delay=True, base_dir=base_dir)  # Disable delay for testing
        
        # Load automation config
        self.automation_config = self._load_automation_config()
        
    def _load_automation_config(self) -> Dict:
        """Load automation configuration from config file."""
        config_path = self.base_dir / "email_automation" / "config" / "automation_config.json"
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
                last_date = datetime.strptime(last_email, "%Y-%m-%d %H:%M:%S")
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
                last_date = datetime.strptime(last_order, "%Y-%m-%d %H:%M:%S")
                days_since = (datetime.now() - last_date).days
                return days_since >= campaign_config['dormant_period_days']
            except Exception as e:
                if self.debug:
                    self.logger.error(f"Error checking dormant period: {e}")
                return False
                
        elif campaign_name == 'level_up':
            # Customers close to next discount level
            amount_to_next = float(customer.get('amountToNextDiscountLevel', 0))
            return amount_to_next <= campaign_config['amount_to_next_level_threshold']
            
        return False
        
    def execute_campaign(self, campaign_name: str, test_mode: bool = True) -> Dict:
        """
        Execute an email campaign.
        
        Args:
            campaign_name: Name of campaign to run ('new', 'dormant', 'level_up')
            test_mode: If True, only sends to test email address
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Starting campaign execution for {campaign_name}")
            
        # Get eligible customers
        eligible_customers = self.get_eligible_customers(campaign_name)
        if not eligible_customers:
            if self.debug:
                self.logger.debug(f"No eligible customers found for {campaign_name} campaign")
            return {'status': 'no_eligible_customers'}
            
        # Initialize email template handler
        template_handler = EmailTemplate(campaign_name, base_dir=self.base_dir)
        
        # Send emails
        emails_sent = 0
        for customer in eligible_customers:
            try:
                # Generate email content
                template_data = {
                    'first_name': customer['fullName'].split(',')[0],
                    'last_name': customer['fullName'].split(',')[1] if ',' in customer['fullName'] else '',
                    'email': customer['email'],
                    'customer_type': customer.get('customerType', ''),
                    'total_orders': customer.get('total_orders', 0),
                    'top_product': customer.get('top_product', ''),
                    'amount_to_next_level': customer.get('amountToNextDiscountLevel', 0),
                    'next_discount_level': customer.get('nextDiscountLevel', 0)
                }
                
                # Select appropriate template
                template_name = template_handler.select_intro_template(customer)
                
                # Generate email
                email_content = template_handler.generate_email(template_name, template_data)
                
                # Send email
                success = self.smtp_client.send_email(
                    to_email='william.j.baltus@regainflow.com' if test_mode else customer['email'],
                    subject=f"Welcome to Advocare - {campaign_name.title()} Campaign",
                    body=email_content,
                    html_body=None
                )
                
                if success:
                    # Update customer record
                    self.customer_manager.update_customer_email(customer['email'], campaign_name)
                    emails_sent += 1
                    
            except Exception as e:
                if self.debug:
                    self.logger.error(f"Error sending email to {customer['email']}: {str(e)}")
                continue
                
        return {
            'status': 'campaign_executed',
            'emails_sent': emails_sent,
            'total_eligible': len(eligible_customers)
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