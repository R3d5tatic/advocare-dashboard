import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Union

from utils.path_manager import path_manager

class CustomerResponseManager:
    """
    Manages customer responses and exclusions for email campaigns.
    Handles:
    - Tracking customer responses
    - Managing exclusions
    - Determining campaign eligibility
    - Managing response history
    """
    
    def __init__(self, debug: bool = False):
        """
        Initialize the response manager.
        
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
            
        # Load response data
        self.responses_file = path_manager.get_email_automation_path("config", "customer_responses.json")
        self.responses_data = self._load_responses()
        
    def _load_responses(self) -> Dict:
        """Load response data from JSON file."""
        try:
            if not self.responses_file.exists():
                # Create file with empty structure if it doesn't exist
                initial_data = {"responses": {}, "excluded_customers": {}}
                with open(self.responses_file, 'w', encoding='utf-8') as f:
                    json.dump(initial_data, f, indent=2)
                return initial_data
                
            with open(self.responses_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error loading responses: {e}")
            return {"responses": {}, "excluded_customers": {}}
            
    def _save_responses(self):
        """Save response data to JSON file."""
        try:
            with open(self.responses_file, 'w', encoding='utf-8') as f:
                json.dump(self.responses_data, f, indent=2)
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error saving responses: {e}")
                
    def mark_customer_responded(self, email: str, campaign: str, notes: str = None) -> bool:
        """
        Mark a customer as having responded to a campaign.
        
        Args:
            email: Customer's email address
            campaign: Campaign they responded to
            notes: Optional notes about the response
            
        Returns:
            bool: True if successful
        """
        try:
            current_time = datetime.now().strftime("%Y-%m-%d")
            
            # Update or create response record
            if email not in self.responses_data["responses"]:
                self.responses_data["responses"][email] = {
                    "last_response_date": current_time,
                    "responded_to_campaign": campaign,
                    "excluded_from_emails": False,
                    "exclusion_reason": None,
                    "campaign_history": [],
                    "last_contact_date": None,
                    "next_eligible_campaign": None,
                    "notes": notes
                }
            else:
                # Update existing record
                self.responses_data["responses"][email].update({
                    "last_response_date": current_time,
                    "responded_to_campaign": campaign,
                    "notes": notes
                })
                
            # Add to campaign history
            self.responses_data["responses"][email]["campaign_history"].append({
                "campaign": campaign,
                "response_date": current_time,
                "action_taken": "marked_responded"
            })
            
            self._save_responses()
            return True
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error marking customer responded: {e}")
            return False
            
    def exclude_customer(self, email: str, reason: str, campaign: str, can_resume_date: str = None) -> bool:
        """
        Exclude a customer from future emails.
        
        Args:
            email: Customer's email address
            reason: Reason for exclusion
            campaign: Campaign they were in when excluded
            can_resume_date: Optional date when they can resume receiving emails
            
        Returns:
            bool: True if successful
        """
        try:
            current_time = datetime.now().strftime("%Y-%m-%d")
            
            # Add to excluded customers
            self.responses_data["excluded_customers"][email] = {
                "exclusion_date": current_time,
                "exclusion_reason": reason,
                "campaign_at_exclusion": campaign,
                "can_resume_date": can_resume_date
            }
            
            # Update response record if exists
            if email in self.responses_data["responses"]:
                self.responses_data["responses"][email].update({
                    "excluded_from_emails": True,
                    "exclusion_reason": reason
                })
                
                # Add to campaign history
                self.responses_data["responses"][email]["campaign_history"].append({
                    "campaign": campaign,
                    "response_date": current_time,
                    "action_taken": "excluded"
                })
            
            self._save_responses()
            return True
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error excluding customer: {e}")
            return False
            
    def resume_customer(self, email: str) -> bool:
        """
        Resume sending emails to a customer.
        
        Args:
            email: Customer's email address
            
        Returns:
            bool: True if successful
        """
        try:
            current_time = datetime.now().strftime("%Y-%m-%d")
            
            # Remove from excluded customers
            if email in self.responses_data["excluded_customers"]:
                del self.responses_data["excluded_customers"][email]
            
            # Update response record if exists
            if email in self.responses_data["responses"]:
                self.responses_data["responses"][email].update({
                    "excluded_from_emails": False,
                    "exclusion_reason": None,
                    "last_contact_date": current_time
                })
                
                # Add to campaign history
                self.responses_data["responses"][email]["campaign_history"].append({
                    "campaign": "resume",
                    "response_date": current_time,
                    "action_taken": "resumed"
                })
            
            self._save_responses()
            return True
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error resuming customer: {e}")
            return False
            
    def is_customer_excluded(self, email: str) -> bool:
        """
        Check if a customer is excluded from emails.
        
        Args:
            email: Customer's email address
            
        Returns:
            bool: True if customer is excluded
        """
        # Check if customer is in excluded list
        if email in self.responses_data["excluded_customers"]:
            # Check if there's a resume date and if it's passed
            exclusion_data = self.responses_data["excluded_customers"][email]
            if exclusion_data.get("can_resume_date"):
                try:
                    resume_date = datetime.strptime(exclusion_data["can_resume_date"], "%Y-%m-%d")
                    if datetime.now() >= resume_date:
                        # Auto-resume if resume date has passed
                        self.resume_customer(email)
                        return False
                except Exception as e:
                    if self.debug:
                        self.logger.error(f"Error checking resume date: {e}")
            return True
            
        # Check response record
        if email in self.responses_data["responses"]:
            return self.responses_data["responses"][email].get("excluded_from_emails", False)
            
        return False
        
    def get_customer_history(self, email: str) -> Optional[Dict]:
        """
        Get a customer's response history.
        
        Args:
            email: Customer's email address
            
        Returns:
            Dict: Customer's response history or None if not found
        """
        return self.responses_data["responses"].get(email)
        
    def get_all_excluded_customers(self) -> Dict:
        """
        Get all excluded customers.
        
        Returns:
            Dict: All excluded customers
        """
        return self.responses_data["excluded_customers"]
        
    def get_all_responses(self) -> Dict:
        """
        Get all customer responses.
        
        Returns:
            Dict: All customer responses
        """
        return self.responses_data["responses"]
        
    def set_reengagement(self, email: str, days: int, campaign: str) -> bool:
        """
        Schedule a customer for re-engagement after a specified number of days.
        
        Args:
            email: Customer's email address
            days: Number of days before re-engagement
            campaign: Campaign to use for re-engagement
            
        Returns:
            bool: True if successful
        """
        try:
            current_time = datetime.now()
            resume_date = (current_time + timedelta(days=days)).strftime("%Y-%m-%d")
            
            # Update or create response record
            if email not in self.responses_data["responses"]:
                self.responses_data["responses"][email] = {
                    "last_response_date": current_time.strftime("%Y-%m-%d"),
                    "responded_to_campaign": campaign,
                    "excluded_from_emails": True,  # Temporarily exclude until re-engagement
                    "exclusion_reason": f"Scheduled re-engagement with {campaign} campaign",
                    "campaign_history": [],
                    "last_contact_date": None,
                    "next_eligible_campaign": campaign,
                    "notes": f"Scheduled for re-engagement after {days} days"
                }
            else:
                # Update existing record
                self.responses_data["responses"][email].update({
                    "excluded_from_emails": True,
                    "exclusion_reason": f"Scheduled re-engagement with {campaign} campaign",
                    "next_eligible_campaign": campaign,
                    "notes": f"Scheduled for re-engagement after {days} days"
                })
            
            # Add to excluded customers with resume date
            self.responses_data["excluded_customers"][email] = {
                "exclusion_date": current_time.strftime("%Y-%m-%d"),
                "exclusion_reason": f"Scheduled re-engagement with {campaign} campaign",
                "campaign_at_exclusion": campaign,
                "can_resume_date": resume_date
            }
            
            # Add to campaign history
            self.responses_data["responses"][email]["campaign_history"].append({
                "campaign": campaign,
                "response_date": current_time.strftime("%Y-%m-%d"),
                "action_taken": f"scheduled_reengagement_{days}_days"
            })
            
            self._save_responses()
            return True
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error setting re-engagement: {e}")
            return False 