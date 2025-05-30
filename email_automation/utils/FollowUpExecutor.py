import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime, timedelta

from utils.path_manager import path_manager
from .CustomerDataManager import CustomerDataManager
from .EmailTemplate import EmailTemplate
from ..clients.SMTPClient import SMTPClient

class FollowUpExecutor:
    """
    Handles execution of follow-up emails for campaigns.
    Manages follow-up sequences and timing based on automation config.
    """

    def __init__(self, debug: bool = False):
        """
        Initialize the follow-up executor.
        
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
            #self.logger.debug("[FollowUpExecutor] Debug mode enabled")
            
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
            
    def get_follow_up_customers(self, campaign_name: Optional[str] = None) -> List[Dict]:
        """
        Get customers who need follow-up emails.
        
        Args:
            campaign_name: Optional campaign name to filter by
            
        Returns:
            List of customers needing follow-ups
        """
        customers = self.customer_manager.customer_info['customers']
        follow_up_customers = []
        
        for customer in customers:
            follow_up = customer.get('follow_up_sequence', {})
            if follow_up and follow_up.get('is_active'):
                if campaign_name is None or follow_up.get('campaign') == campaign_name:
                    # Check if it's time for next follow-up
                    if self._is_time_for_follow_up(customer, follow_up):
                        follow_up_customers.append(customer)
                        
        return follow_up_customers
        
    def _is_time_for_follow_up(self, customer: Dict, follow_up: Dict) -> bool:
        """
        Check if it's time to send the next follow-up email.
        
        Args:
            customer: Customer data
            follow_up: Follow-up sequence data
            
        Returns:
            True if it's time for next follow-up
        """
        campaign = follow_up.get('campaign')
        if not campaign:
            return False
            
        # Get follow-up sequence from config
        campaign_config = self.automation_config['campaigns'][campaign]
        sequence = campaign_config['follow_up_sequence']
        
        # Get current follow-up count
        follow_up_count = follow_up.get('follow_up_count', 0)
        if follow_up_count >= len(sequence):
            return False
            
        # Get last follow-up date
        last_follow_up = follow_up.get('last_follow_up_date')
        if not last_follow_up:
            return True
            
        # Calculate days since last follow-up
        try:
            # Handle both date formats
            try:
                last_date = datetime.strptime(last_follow_up, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                last_date = datetime.strptime(last_follow_up, "%Y-%m-%d")
                
            days_since = (datetime.now() - last_date).days
            
            # Check if enough days have passed
            required_days = sequence[follow_up_count]['day']
            return days_since >= required_days
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error checking follow-up timing: {e}")
            return False
            
    def execute_follow_up(self, campaign_name, test_mode=False, email_limit=None):
        """
        Execute a follow-up campaign for customers who haven't responded.
        
        Args:
            campaign_name (str): Name of the campaign to execute
            test_mode (bool): If True, send to test email instead of actual customers
            email_limit (int): Maximum number of emails to send (None for no limit)
            
        Returns:
            dict: Results of the follow-up execution
        """
        self.logger.info(f"Executing follow-ups for campaign: {campaign_name}")
        
        # Initialize template handler for this campaign
        self.template_handler = EmailTemplate(campaign_name)
        
        # Get customers who need follow-up
        follow_up_customers = self.get_follow_up_customers(campaign_name)
        total_eligible = len(follow_up_customers)
        
        if self.debug:
            self.logger.debug(f"Found {total_eligible} customers needing follow-ups for {campaign_name}")
        
        if total_eligible == 0:
            self.logger.info(f"No follow-ups needed for {campaign_name} campaign. This could be because:")
            self.logger.info("1. No customers are in an active follow-up sequence")
            self.logger.info("2. All customers have completed their follow-up sequences")
            self.logger.info("3. Not enough time has passed since the last follow-up")
            return {
                'status': 'no_follow_up_needed',
                'message': 'No customers need follow-up emails at this time',
                'total_eligible': 0,
                'emails_sent': 0
            }
        
        # Apply email limit if specified
        if email_limit is not None:
            if email_limit <= 0:
                return {
                    'status': 'invalid_email_limit',
                    'error': 'Email limit must be greater than 0',
                    'total_eligible': total_eligible,
                    'emails_sent': 0
                }
            follow_up_customers = follow_up_customers[:email_limit]
        
        # Send follow-up emails
        emails_sent = 0
        failed_emails = 0
        try:
            # Initialize template handler for this campaign
            self.template_handler = EmailTemplate(campaign_name)
            
            # Get customers who need follow-up
            follow_up_customers = self.get_follow_up_customers(campaign_name)
            total_eligible = len(follow_up_customers)
            
            if self.debug:
                self.logger.debug(f"Found {total_eligible} customers needing follow-ups for {campaign_name}")
            
            if total_eligible == 0:
                return {
                    'status': 'no_follow_up_needed',
                    'total_eligible': 0,
                    'emails_sent': 0
                }
            
            # Apply email limit if specified
            if email_limit is not None:
                if email_limit <= 0:
                    return {
                        'status': 'invalid_email_limit',
                        'error': 'Email limit must be greater than 0',
                        'total_eligible': total_eligible,
                        'emails_sent': 0
                    }
                follow_up_customers = follow_up_customers[:email_limit]
            
            # Send follow-up emails
            emails_sent = 0
            failed_emails = 0
            generated_emails = []
            
            for customer in follow_up_customers:
                try:
                    # Check if we've hit the email limit
                    if email_limit is not None and emails_sent >= email_limit:
                        break
                        
                    # Get follow-up template
                    follow_up = customer.get('follow_up_sequence', {})
                    follow_up_count = follow_up.get('follow_up_count', 0)
                    campaign_config = self.automation_config['campaigns'][campaign_name]
                    sequence = campaign_config['follow_up_sequence']
                    
                    if follow_up_count >= len(sequence):
                        continue
                        
                    template_name = f"follow_up_{follow_up_count + 1}.txt"
                    
                    if self.debug:
                        self.logger.debug(f"Generating follow-up {follow_up_count + 1} for {customer['email']} using template {template_name}")
                    
                    # Generate follow-up email
                    template_data = self.template_handler.prepare_template_data(customer)
                    email = self.template_handler.generate_email(template_name, template_data)
                    
                    # Store generated email for preview
                    generated_emails.append({
                        'to': customer['email'],
                        'subject': email['subject'],
                        'body': email['body'],
                        'template': template_name,
                        'campaign': campaign_name,
                        'follow_up_count': follow_up_count + 1
                    })
                    
                    if self.debug:
                        self.logger.debug(f"Generated email for {customer['email']}: {template_name}")
                    
                    # Send email
                    if test_mode:
                        recipient = self.automation_config['test_email']
                    else:
                        recipient = customer['email']
                        
                    success = self.smtp_client.send_email(
                        recipient,
                        email['subject'],
                        email['body']
                    )
                    
                    if success:
                        emails_sent += 1
                        # Update follow-up sequence
                        self.customer_manager.update_follow_up(
                            customer['email'],
                            template_name
                        )
                    else:
                        failed_emails += 1
                    
                except Exception as e:
                    if self.debug:
                        self.logger.error(f"Error generating follow-up for {customer['email']}: {str(e)}")
                    failed_emails += 1
                    continue
            
            return {
                'status': 'follow_up_executed',
                'total_eligible': total_eligible,
                'emails_sent': emails_sent,
                'failed_emails': failed_emails,
                'email_limit': email_limit,
                'emails': generated_emails
            }
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error executing follow-up for {campaign_name}: {str(e)}")
            return {
                'status': 'error',
                'error': str(e)
            }

if __name__ == "__main__":
    # Test the follow-up executor
    executor = FollowUpExecutor(debug=True)
    
    # Test each campaign type
    for campaign in ['new', 'dormant', 'level_up']:
        print(f"\n🧪 Testing {campaign} campaign follow-ups...")
        result = executor.execute_follow_up(campaign, test_mode=True)
        print(f"Result: {result['status']}")
        if result['status'] == 'follow_up_executed':
            print(f"✅ Sent {result['emails_sent']} follow-up emails!")
        else:
            print(f"❌ No follow-ups needed: {result['status']}") 