from pathlib import Path
from typing import Dict, List, Optional
import logging
from datetime import datetime

from utils.CustomerTracker import CustomerDataManager
from utils.EmailTemplate import EmailTemplate
from clients.SMTPClient import SMTPClient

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
        eligible_customers = self.customer_manager.get_eligible_customers(campaign_name)
        if not eligible_customers:
            if self.debug:
                self.logger.debug(f"No eligible customers found for {campaign_name} campaign")
            return {'status': 'no_eligible_customers'}
            
        if self.debug:
            self.logger.debug(f"Found {len(eligible_customers)} eligible customers")
            
        # Initialize email template handler
        template_handler = EmailTemplate(campaign_name, base_dir=self.base_dir)
        
        # Prepare emails
        emails_to_send = []
        for customer in eligible_customers:
            # Generate email content
            template_data = {
                'first_name': customer['fullName'].split(',')[0],  # Get first name
                'last_name': customer['fullName'].split(',')[1] if ',' in customer['fullName'] else '',
                'email': customer['email'],
                'customer_type': customer.get('customerType', ''),
                'total_orders': customer.get('total_orders', 0),
                'top_product': customer.get('top_product', ''),
                'amount_to_next_level': customer.get('amountToNextDiscountLevel', 0),
                'next_discount_level': customer.get('nextDiscountLevel', 0)
            }
            
            # Generate email using template
            try:
                email_content = template_handler.generate_email(
                    'intro_email.txt',  # This matches the file in email_templates
                    template_data
                )
                
                # Prepare email data
                email_data = {
                    'to_email': 'william.j.baltus@regainflow.com' if test_mode else customer['email'],
                    'subject': f"Test Email - {campaign_name} Campaign",
                    'body': email_content,
                    'html_body': None  # Add HTML version if needed
                }
                
                emails_to_send.append(email_data)
                
            except Exception as e:
                if self.debug:
                    self.logger.error(f"Error generating email for {customer['email']}: {str(e)}")
                continue
                
        if not emails_to_send:
            if self.debug:
                self.logger.debug("No emails prepared for sending")
            return {'status': 'no_emails_prepared'}
            
        # Send emails
        if test_mode:
            # Send just the first email as a test
            test_email = emails_to_send[0]
            success = self.smtp_client.send_email(
                to_email=test_email['to_email'],
                subject=test_email['subject'],
                body=test_email['body'],
                html_body=test_email['html_body']
            )
            
            return {
                'status': 'test_sent' if success else 'test_failed',
                'test_email': test_email
            }
        else:
            # Send all emails
            results = self.smtp_client.send_bulk_emails(emails_to_send)
            return {
                'status': 'bulk_sent',
                'results': results
            }

if __name__ == "__main__":
    # Test the campaign executor
    executor = CampaignExecutor(debug=True)
    
    # Test each campaign type
    for campaign in ['new', 'dormant', 'level_up']:
        print(f"\n🧪 Testing {campaign} campaign...")
        result = executor.execute_campaign(campaign, test_mode=True)
        print(f"Result: {result['status']}")
        if result['status'] == 'test_sent':
            print("✅ Test email sent successfully!")
        else:
            print(f"❌ Test failed: {result['status']}") 