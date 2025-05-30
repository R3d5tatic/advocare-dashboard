#!/usr/bin/env python3
import argparse
import logging
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime

from email_automation.utils.CustomerDataManager import CustomerDataManager
from email_automation.clients.SMTPClient import SMTPClient
from email_automation.utils.CampaignExecutor import CampaignExecutor
from email_automation.utils.FollowUpExecutor import FollowUpExecutor

class EmailAutomationPipeline:
    """
    Main pipeline for executing email campaigns and follow-ups.
    Handles:
    - Running all operations (campaigns + follow-ups)
    - Running only campaigns
    - Running only follow-ups
    - Running specific campaigns or follow-ups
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
        self.follow_up_executor = FollowUpExecutor(base_dir=base_dir, debug=debug)
        self.smtp_client = SMTPClient(disable_delay=True, base_dir=base_dir)  # Disable delay for testing
        
    def run_all(self, test_mode: bool = True) -> Dict:
        """
        Run both campaigns and follow-ups for all eligible customers.
        
        Args:
            test_mode: If True, only sends to test email address
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug("Running all operations (campaigns + follow-ups)")
            
        # Run campaigns first
        campaign_results = self.run_campaigns(test_mode=test_mode)
        
        # Then run follow-ups
        follow_up_results = self.run_follow_ups(test_mode=test_mode)
        
        return {
            'campaign_results': campaign_results,
            'follow_up_results': follow_up_results
        }
        
    def run_campaigns(self, campaign_name: Optional[str] = None, test_mode: bool = True) -> Dict:
        """
        Run campaigns for eligible customers.
        
        Args:
            campaign_name: Optional campaign name to run
            test_mode: If True, only sends to test email address
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Running campaigns: {campaign_name or 'all'}")
            
        if campaign_name:
            # Run specific campaign
            return self.campaign_executor.execute_campaign(campaign_name, test_mode)
        else:
            # Run all campaigns
            results = {}
            for campaign in ['new', 'dormant', 'level_up']:
                if self.debug:
                    self.logger.debug(f"Running campaign: {campaign}")
                results[campaign] = self.campaign_executor.execute_campaign(campaign, test_mode)
            return results
            
    def run_follow_ups(self, campaign_name: Optional[str] = None, test_mode: bool = True) -> Dict:
        """
        Run follow-ups for eligible customers.
        
        Args:
            campaign_name: Optional campaign name to run follow-ups for
            test_mode: If True, only sends to test email address
            
        Returns:
            Dict with execution results
        """
        if self.debug:
            self.logger.debug(f"Running follow-ups: {campaign_name or 'all'}")
            
        return self.follow_up_executor.execute_follow_ups(campaign_name, test_mode)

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
    args = parser.parse_args()
    
    # Initialize pipeline
    pipeline = EmailAutomationPipeline(debug=args.debug)
    
    # Determine test mode
    test_mode = not args.production
    
    # Run pipeline based on arguments
    if args.mode == 'all':
        results = pipeline.run_all(test_mode)
    elif args.mode == 'campaigns':
        results = pipeline.run_campaigns(args.campaign, test_mode)
    else:  # follow-ups
        results = pipeline.run_follow_ups(args.campaign, test_mode)
        
    # Print results
    print("\n📊 Pipeline Results:")
    print(f"Mode: {args.mode}")
    print(f"Campaign: {args.campaign or 'all'}")
    print(f"Test Mode: {test_mode}")
    print("\nResults:")
    print(results)

if __name__ == "__main__":
    main()
