import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime, timedelta

from email_automation.utils.CustomerDataManager import CustomerDataManager
from utils.EmailTemplate import EmailTemplate
from clients.SMTPClient import SMTPClient

class FollowUpExecutor:
    """
    Handles execution of follow-up emails for campaigns.
    Manages follow-up sequences and timing based on automation config.
    """

    def __init__(self, base_dir: Path = None, debug: bool = False):
        """
        Initialize the follow-up executor.
        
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
            last_date = datetime.strptime(last_follow_up, "%Y-%m-%d %H:%M:%S")
            days_since = (datetime.now() - last_date).days
            
            # Check if enough days have passed
            required_days = sequence[follow_up_count]['day']
            return days_since >= required_days
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error checking follow-up timing: {e}")
            return False
            
    def execute_follow_ups(self, campaign_name: Optional[str] = None, test_mode: bool = True) -> Dict:
        """
        Execute follow-up emails for eligible customers.
        
        Args:
            campaign_name: Optional campaign name to filter by
            test_mode: If True, only sends to test email address
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Starting follow-up execution for {campaign_name or 'all campaigns'}")
            
        # Get customers needing follow-ups
        follow_up_customers = self.get_follow_up_customers(campaign_name)
        if not follow_up_customers:
            if self.debug:
                self.logger.debug("No customers need follow-ups")
            return {'status': 'no_follow_ups_needed'}
            
        # Send follow-up emails
        emails_sent = 0
        for customer in follow_up_customers:
            campaign = customer['follow_up_sequence']['campaign']
            template_handler = EmailTemplate(campaign, base_dir=self.base_dir)
            
            # Get next template in sequence
            follow_up_count = customer['follow_up_sequence'].get('follow_up_count', 0)
            campaign_config = self.automation_config['campaigns'][campaign]
            sequence = campaign_config['follow_up_sequence']
            
            if follow_up_count >= len(sequence):
                continue
                
            next_template = sequence[follow_up_count]['template']
            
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
            
            try:
                email_content = template_handler.generate_email(next_template, template_data)
                
                # Send email
                success = self.smtp_client.send_email(
                    to_email='william.j.baltus@regainflow.com' if test_mode else customer['email'],
                    subject=f"Follow-up: {campaign} Campaign",
                    body=email_content,
                    html_body=None
                )
                
                if success:
                    # Update follow-up sequence
                    self.customer_manager.update_follow_up(customer['email'], next_template)
                    emails_sent += 1
                    
            except Exception as e:
                if self.debug:
                    self.logger.error(f"Error sending follow-up to {customer['email']}: {str(e)}")
                    
        return {
            'status': 'follow_ups_sent',
            'emails_sent': emails_sent
        }

if __name__ == "__main__":
    # Test the follow-up executor
    executor = FollowUpExecutor(debug=True)
    
    # Test each campaign type
    for campaign in ['new', 'dormant', 'level_up']:
        print(f"\n🧪 Testing {campaign} campaign follow-ups...")
        result = executor.execute_follow_ups(campaign, test_mode=True)
        print(f"Result: {result['status']}")
        if result['status'] == 'follow_ups_sent':
            print(f"✅ Sent {result['emails_sent']} follow-up emails!")
        else:
            print(f"❌ No follow-ups needed: {result['status']}") 