#!/usr/bin/env python3
import argparse
import logging
from typing import Dict, Optional

from utils.path_manager import path_manager
from .utils.CustomerDataManager import CustomerDataManager
from .clients.SMTPClient import SMTPClient
from .utils.CampaignExecutor import CampaignExecutor
from .utils.FollowUpExecutor import FollowUpExecutor

class EmailAutomationPipeline:
    """
    Main pipeline for executing email campaigns and follow-ups.
    Handles:
    - Running all operations (campaigns + follow-ups)
    - Running only campaigns
    - Running only follow-ups
    - Running specific campaigns or follow-ups
    """
    
    def __init__(self, debug: bool = False):
        """
        Initialize the pipeline.
        
        Args:
            debug: Enable debug logging
        """
        self.base_dir = path_manager.get_email_automation_path()
        self.debug = debug
        
        # Setup logging
        if debug:
            logging.basicConfig(
                level=logging.DEBUG,
                format='%(asctime)s - [%(filename)s] - %(levelname)s - %(message)s'
            )
            self.logger = logging.getLogger(__name__)
            #self.logger.debug("[Pipeline]Debug mode enabled")
            
        # Initialize components
        self.customer_manager = CustomerDataManager(debug=debug)
        self.campaign_executor = CampaignExecutor(debug=debug)
        self.follow_up_executor = FollowUpExecutor(debug=debug)
        self.smtp_client = SMTPClient(disable_delay=True)  # Disable delay for testing
        
    def run_all(self, test_mode: bool = True, email_limit: Optional[int] = None) -> Dict:
        """
        Run both campaigns and follow-ups for all eligible customers.
        
        Args:
            test_mode: If True, only sends to test email address
            email_limit: Maximum number of emails to send per campaign
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Running all operations with test_mode={test_mode}, email_limit={email_limit}")
            
        # Run campaigns first
        campaign_results = self.run_campaigns(test_mode=test_mode, email_limit=email_limit)
        
        # Then run follow-ups
        follow_up_results = self.run_follow_ups(test_mode=test_mode, email_limit=email_limit)
        
        return {
            'campaign_results': campaign_results,
            'follow_up_results': follow_up_results
        }
        
    def run_campaigns(self, campaign_name: Optional[str] = None, test_mode: bool = True, email_limit: Optional[int] = None) -> Dict:
        """
        Run campaigns for eligible customers, considering campaign priority.
        
        Args:
            campaign_name: Optional campaign name to run
            test_mode: If True, only sends to test email address
            email_limit: Maximum number of emails to send per campaign
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Running campaigns: {campaign_name or 'all'} with test_mode={test_mode}, email_limit={email_limit}")
            
        if campaign_name:
            # Run specific campaign
            return self.campaign_executor.execute_campaign(campaign_name, test_mode, email_limit)
        else:
            # Run all campaigns with priority consideration
            # Get all customers organized by their highest priority campaign
            campaign_customers = self.campaign_executor.get_all_eligible_customers_by_priority()
            
            results = {}
            for campaign in ['new', 'dormant', 'level_up']:
                if self.debug:
                    self.logger.debug(f"Running campaign: {campaign} with {len(campaign_customers[campaign])} priority customers")
                
                # Execute campaign with the priority-filtered customer list
                result = self.campaign_executor.execute_campaign_with_customers(
                    campaign, 
                    campaign_customers[campaign], 
                    test_mode, 
                    email_limit
                )
                results[campaign] = result
                
            return results
            
    def run_follow_ups(self, campaign_name: Optional[str] = None, test_mode: bool = True, email_limit: Optional[int] = None) -> Dict:
        """
        Run follow-ups for eligible customers.
        
        Args:
            campaign_name: Optional campaign name to run follow-ups for
            test_mode: If True, only sends to test email address
            email_limit: Maximum number of emails to send per campaign
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Running follow-ups: {campaign_name or 'all'} with test_mode={test_mode}, email_limit={email_limit}")
            
        return self.follow_up_executor.execute_follow_up(campaign_name, test_mode, email_limit)

def main():
    parser = argparse.ArgumentParser(description='Email Automation Pipeline')
    parser.add_argument('--mode', choices=['all', 'campaigns', 'follow-ups'],
                      default='all', help='Pipeline mode (default: all)')
    parser.add_argument('--campaign', choices=['new', 'dormant', 'level_up'],
                      help='Specific campaign to run (optional)')
    parser.add_argument('--production', action='store_true',
                      help='Run in production mode (default: test mode)')
    parser.add_argument('--debug', action='store_true',
                      help='Enable debug logging')
    parser.add_argument('--email-limit', type=int,
                      help='Maximum number of emails to send per campaign')
    args = parser.parse_args()
    
    # Initialize pipeline
    pipeline = EmailAutomationPipeline(debug=args.debug)
    
    # Determine test mode
    test_mode = not args.production
    
    # Run pipeline based on arguments
    if args.mode == 'all':
        results = pipeline.run_all(test_mode, args.email_limit)
    elif args.mode == 'campaigns':
        results = pipeline.run_campaigns(args.campaign, test_mode, args.email_limit)
    else:  # follow-ups
        results = pipeline.run_follow_ups(args.campaign, test_mode, args.email_limit)
        
    # Print results
    print("\n📊 Pipeline Results:")
    print(f"Mode: {args.mode}")
    print(f"Campaign: {args.campaign or 'all'}")
    print(f"Test Mode: {test_mode}")
    print(f"Email Limit: {args.email_limit}")
    print("\nResults:")
    print(results)

if __name__ == "__main__":
    main()
