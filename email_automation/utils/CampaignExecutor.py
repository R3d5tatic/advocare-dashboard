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
        Get customers eligible for a specific campaign, considering campaign priority.
        Only returns customers for whom this campaign is their highest priority.
        
        Args:
            campaign_name: Name of campaign to check eligibility for
            
        Returns:
            List of eligible customers for this specific campaign
        """
        if self.debug:
            self.logger.debug(f"Getting eligible customers for {campaign_name} campaign (with priority consideration)")
            
        customers = self.customer_manager.customer_info['customers']
        eligible_customers = []
        
        for customer in customers:
            # Check if this customer is eligible for this specific campaign
            if self._is_eligible_for_campaign(customer, campaign_name):
                # Check if this is the highest priority campaign for this customer
                highest_priority_campaign = self._get_highest_priority_campaign(customer)
                if highest_priority_campaign == campaign_name:
                    eligible_customers.append(customer)
                    if self.debug:
                        self.logger.debug(f"Customer {customer['email']} eligible for {campaign_name} (highest priority)")
                else:
                    if self.debug:
                        self.logger.debug(f"Customer {customer['email']} eligible for {campaign_name} but {highest_priority_campaign} has higher priority")
                
        if self.debug:
            self.logger.debug(f"Found {len(eligible_customers)} eligible customers for {campaign_name} campaign")
            
        return eligible_customers
    
    def _get_highest_priority_campaign(self, customer: Dict) -> str:
        """
        Determine the highest priority campaign for a customer.
        
        Args:
            customer: Customer data
            
        Returns:
            Name of the highest priority campaign the customer is eligible for, or None if not eligible for any
        """
        campaign_priority = self.automation_config['global_settings']['campaign_priority']
        
        # Check each campaign in priority order (highest priority first)
        for campaign in campaign_priority:
            if self._is_eligible_for_campaign(customer, campaign):
                if self.debug:
                    self.logger.debug(f"Customer {customer['email']} highest priority campaign: {campaign}")
                return campaign
        
        # Customer is not eligible for any campaign
        if self.debug:
            self.logger.debug(f"Customer {customer['email']} not eligible for any campaign")
        return None
    
    def get_all_eligible_customers_by_priority(self) -> Dict[str, List[Dict]]:
        """
        Get all eligible customers organized by their highest priority campaign.
        This ensures no customer appears in multiple campaigns.
        
        Returns:
            Dictionary mapping campaign names to lists of eligible customers
        """
        if self.debug:
            self.logger.debug("Getting all eligible customers organized by priority")
            
        customers = self.customer_manager.customer_info['customers']
        campaign_customers = {
            'new': [],
            'dormant': [],
            'level_up': []
        }
        
        for customer in customers:
            highest_priority = self._get_highest_priority_campaign(customer)
            if highest_priority:
                campaign_customers[highest_priority].append(customer)
                if self.debug:
                    self.logger.debug(f"Customer {customer['email']} assigned to {highest_priority} campaign")
        
        if self.debug:
            for campaign, customer_list in campaign_customers.items():
                self.logger.debug(f"{campaign} campaign: {len(customer_list)} customers")
                
        return campaign_customers
        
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
        
        # Check global cooldown period
        last_email = customer.get('last_email_date')
        if last_email:
            try:
                # Handle both date formats
                try:
                    last_date = datetime.strptime(last_email, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    last_date = datetime.strptime(last_email, "%Y-%m-%d")
                    
                days_since = (datetime.now() - last_date).days
                if days_since < self.automation_config['global_settings']['cooldown_days']:
                    return False
            except Exception as e:
                if self.debug:
                    self.logger.error(f"Error checking cooldown period: {e}")
                return False
                
        # Campaign-specific eligibility checks
        if campaign_name == 'new':
            # New customers who haven't received a welcome email AND have no order history
            has_received_welcome = customer.get('has_received_welcome', False)
            
            # Safely check for order history
            total_orders = customer.get('total_orders')
            total_orders = 0 if total_orders is None else total_orders
            last_order_date = customer.get('lastOrderDate')
            has_order_history = total_orders > 0 or last_order_date is not None
            
            # Only eligible if they haven't received welcome AND have no order history
            is_eligible = not has_received_welcome and not has_order_history
            
            if self.debug:
                self.logger.debug(f"Customer {customer.get('email')} new campaign eligibility: has_received_welcome={has_received_welcome}, total_orders={total_orders}, last_order_date={last_order_date}, has_order_history={has_order_history}, eligible={is_eligible}")
            
            return is_eligible
            
        elif campaign_name == 'dormant':
            # Customers who have ordered before but haven't ordered recently
            # Safely check for order history
            total_orders = customer.get('total_orders')
            total_orders = 0 if total_orders is None else total_orders
            last_order_date = customer.get('lastOrderDate')
            has_order_history = total_orders > 0 or last_order_date is not None
            
            if not has_order_history:
                if self.debug:
                    self.logger.debug(f"Customer {customer.get('email')} not eligible for dormant campaign: no order history")
                return False  # No order history, not eligible for dormant campaign
                
            # Check if they haven't ordered in X days
            last_order = customer.get('lastOrderDate')
            if not last_order:
                if self.debug:
                    self.logger.debug(f"Customer {customer.get('email')} not eligible for dormant campaign: no last order date")
                return False
            try:
                # Handle both date formats
                try:
                    last_date = datetime.strptime(last_order, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    last_date = datetime.strptime(last_order, "%Y-%m-%d")
                    
                days_since = (datetime.now() - last_date).days
                required_days = campaign_config['dormant_period_days']
                is_eligible = days_since >= required_days
                
                if self.debug:
                    self.logger.debug(f"Customer {customer.get('email')} dormant campaign eligibility: days_since={days_since}, required_days={required_days}, eligible={is_eligible}")
                
                return is_eligible
            except Exception as e:
                if self.debug:
                    self.logger.error(f"Error checking dormant period: {e}")
                return False
                
        elif campaign_name == 'level_up':
            # Customers close to next discount level (must have order history)
            # Safely check for order history
            total_orders = customer.get('total_orders')
            total_orders = 0 if total_orders is None else total_orders
            last_order_date = customer.get('lastOrderDate')
            has_order_history = total_orders > 0 or last_order_date is not None
            
            if not has_order_history:
                if self.debug:
                    self.logger.debug(f"Customer {customer.get('email')} not eligible for level_up campaign: no order history")
                return False  # No order history, not eligible for level_up campaign
                
            # Check if they're close to next discount level
            amount_to_next = customer.get('amountToNextDiscountLevel')
            if amount_to_next is None:
                amount_to_next = 500.0  # Default value when null
            else:
                try:
                    amount_to_next = float(amount_to_next)
                except (ValueError, TypeError):
                    amount_to_next = 500.0  # Default if conversion fails
            
            threshold = campaign_config['amount_to_next_level_threshold']
            is_eligible = amount_to_next <= threshold
            
            if self.debug:
                self.logger.debug(f"Customer {customer.get('email')} level_up campaign eligibility: amount_to_next={amount_to_next}, threshold={threshold}, eligible={is_eligible}")
            
            return is_eligible
            
        return False
        
    def execute_campaign(self, campaign_name, test_mode=False, email_limit=None):
        """
        Execute a campaign by getting eligible customers and generating emails for preview.
        Only generates emails for preview - actual sending happens through Streamlit UI.
        
        Args:
            campaign_name (str): Name of the campaign to execute
            test_mode (bool): If True, will use test email for preview
            email_limit (int): Maximum number of emails to generate (None for no limit)
            
        Returns:
            dict: Results of the campaign generation
        """
        self.logger.info(f"Generating campaign emails for: {campaign_name}")
        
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
        
        # Generate emails
        generated_emails = []
        failed_emails = []
        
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
                    'campaign': campaign_name,
                    'customer_data': customer  # Store customer data for later use
                })
                
                if self.debug:
                    self.logger.debug(f"Generated email for {customer['email']}: {template_name}")
                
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
    
    def execute_campaign_with_customers(self, campaign_name: str, customers: List[Dict], test_mode: bool = False, email_limit: Optional[int] = None):
        """
        Execute a campaign with a pre-filtered list of customers.
        This is used for priority-based execution to ensure no customer conflicts.
        
        Args:
            campaign_name (str): Name of the campaign to execute
            customers (List[Dict]): Pre-filtered list of customers for this campaign
            test_mode (bool): If True, will use test email for preview
            email_limit (int): Maximum number of emails to generate (None for no limit)
            
        Returns:
            dict: Results of the campaign generation
        """
        self.logger.info(f"Generating campaign emails for: {campaign_name} with {len(customers)} pre-filtered customers")
        
        if not customers:
            self.logger.info(f"No customers provided for {campaign_name} campaign")
            return {"status": "no_eligible_customers", "message": "No customers provided for this campaign"}
            
        # Apply email limit if specified
        if email_limit:
            customers = customers[:email_limit]
        
        # Initialize template handler for this campaign
        self.template_handler = EmailTemplate(campaign_name)
        
        # Generate emails
        generated_emails = []
        failed_emails = []
        
        for customer in customers:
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
                    'campaign': campaign_name,
                    'customer_data': customer  # Store customer data for later use
                })
                
                if self.debug:
                    self.logger.debug(f"Generated email for {customer['email']}: {template_name}")
                
            except Exception as e:
                self.logger.error(f"Error processing customer {customer['email']}: {str(e)}")
                failed_emails.append(customer['email'])
                continue
        
        return {
            'status': 'campaign_executed',
            'total_eligible': len(customers),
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