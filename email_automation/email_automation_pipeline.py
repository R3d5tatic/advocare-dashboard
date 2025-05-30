#!/usr/bin/env python3
import argparse
import logging
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

from utils.CustomerTracker import CustomerDataManager
from utils.EmailTemplate import EmailTemplate
from clients.SMTPClient import SMTPClient
from utils.CampaignExecutor import CampaignExecutor

class EmailAutomationPipeline:
    """
    Main pipeline for executing email campaigns and follow-ups.
    Handles:
    - Running specific campaigns
    - Running all campaigns
    - Sending follow-ups for specific campaigns
    - Sending follow-ups for all campaigns
    - Running campaigns with follow-ups
    """
    
    def __init__(self, base_dir: Path = None, debug: bool = False):
        """
        Initialize the pipeline.
        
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
        self.campaign_executor = CampaignExecutor(base_dir=base_dir, debug=debug)
        self.smtp_client = SMTPClient(disable_delay=True, base_dir=base_dir)  # Disable delay for testing
        
    def run_campaign(self, campaign_name: str, test_mode: bool = True) -> Dict:
        """
        Run a specific campaign.
        
        Args:
            campaign_name: Name of campaign to run
            test_mode: If True, only sends to test email address
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Running campaign: {campaign_name}")
            
        return self.campaign_executor.execute_campaign(campaign_name, test_mode)
        
    def run_all_campaigns(self, test_mode: bool = True) -> Dict[str, Dict]:
        """
        Run all available campaigns.
        
        Args:
            test_mode: If True, only sends to test email address
            
        Returns:
            Dict mapping campaign names to their execution results
        """
        results = {}
        for campaign in ['new', 'dormant', 'level_up']:
            if self.debug:
                self.logger.debug(f"Running campaign: {campaign}")
            results[campaign] = self.run_campaign(campaign, test_mode)
        return results
        
    def send_follow_ups(self, campaign_name: Optional[str] = None, test_mode: bool = True) -> Dict:
        """
        Send follow-up emails for a specific campaign or all campaigns.
        
        Args:
            campaign_name: Optional campaign name to send follow-ups for
            test_mode: If True, only sends to test email address
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Sending follow-ups for campaign: {campaign_name or 'all'}")
            
        # Get customers with active follow-up sequences
        customers = self.customer_manager.customer_info['customers']
        follow_up_customers = []
        
        for customer in customers:
            follow_up = customer.get('follow_up_sequence', {})
            if follow_up and follow_up.get('is_active'):
                if campaign_name is None or follow_up.get('campaign') == campaign_name:
                    follow_up_customers.append(customer)
                    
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
            campaign_config = self.customer_manager.automation_config['campaigns'][campaign]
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
                    to_email='william.j.baltus@regainflow.com',  # Always send to test email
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
        
    def run_campaign_with_follow_ups(self, campaign_name: Optional[str] = None, test_mode: bool = True) -> Dict:
        """
        Run campaign(s) and immediately send follow-ups.
        
        Args:
            campaign_name: Optional campaign name to run
            test_mode: If True, only sends to test email address
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Running campaign with follow-ups: {campaign_name or 'all'}")
            
        # Run campaign(s)
        if campaign_name:
            campaign_results = self.run_campaign(campaign_name, test_mode)
        else:
            campaign_results = self.run_all_campaigns(test_mode)
            
        # Send follow-ups
        follow_up_results = self.send_follow_ups(campaign_name, test_mode)
        
        return {
            'campaign_results': campaign_results,
            'follow_up_results': follow_up_results
        }

def main():
    parser = argparse.ArgumentParser(description='Email Automation Pipeline')
    parser.add_argument('--campaign', choices=['new', 'dormant', 'level_up', 'all'],
                      help='Campaign to run (default: all)')
    parser.add_argument('--mode', choices=['campaign', 'follow-up', 'both'],
                      default='both', help='Pipeline mode (default: both)')
    parser.add_argument('--production', action='store_true',
                      help='Run in production mode (default: test mode)')
    parser.add_argument('--debug', action='store_true',
                      help='Enable debug logging')
    args = parser.parse_args()
    
    # Initialize pipeline
    pipeline = EmailAutomationPipeline(debug=args.debug)
    
    # Determine test mode
    test_mode = not args.production
    
    # Run pipeline based on arguments
    if args.mode == 'campaign':
        if args.campaign == 'all':
            results = pipeline.run_all_campaigns(test_mode)
        else:
            results = pipeline.run_campaign(args.campaign, test_mode)
    elif args.mode == 'follow-up':
        results = pipeline.send_follow_ups(args.campaign, test_mode)
    else:  # both
        results = pipeline.run_campaign_with_follow_ups(args.campaign, test_mode)
        
    # Print results
    print("\n📊 Pipeline Results:")
    print(f"Mode: {args.mode}")
    print(f"Campaign: {args.campaign or 'all'}")
    print(f"Test Mode: {test_mode}")
    print("\nResults:")
    print(results)

if __name__ == "__main__":
    main()
