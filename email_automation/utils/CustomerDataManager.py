import json
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import argparse
import logging

from utils.path_manager import path_manager

class CustomerDataManager:
    def __init__(self, debug: bool = False):
        """
        Initialize the CustomerDataManager.
        
        Args:
            debug: Enable debug logging
        """
        # Setup logging
        self.debug = debug
        if debug:
            logging.basicConfig(
                level=logging.DEBUG,
                format='%(asctime)s - [%(filename)s] - %(levelname)s - %(message)s'
            )
            self.logger = logging.getLogger(__name__)
            #self.logger.debug("[CustomerDataManager] Debug mode enabled")
        
        # Setup paths using path manager
        self.data_dir = path_manager.get_path("data")
        self.customer_info_path = self.data_dir / "customer_info.json"
        self.historical_data_dir = self.data_dir / "historical_data"
        self.config_dir = path_manager.get_email_automation_path("config")
        
        # if self.debug:
        #     self.logger.debug(f"Data directory: {self.data_dir}")
        #     self.logger.debug(f"Customer info path: {self.customer_info_path}")
        #     self.logger.debug(f"Historical data directory: {self.historical_data_dir}")
        #     self.logger.debug(f"Config directory: {self.config_dir}")
        
        # Ensure directories exist
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.historical_data_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize or load customer info
        self.customer_info = self._load_or_create_customer_info()
        
        # Load automation config
        self.automation_config = self._load_automation_config()
        
    def _load_automation_config(self) -> Dict:
        """Load automation configuration file."""
        config_path = self.config_dir / "automation_config.json"
        if config_path.exists():
            # if self.debug:
            #     self.logger.debug(f"Loading automation config from {config_path}")
            with open(config_path, 'r') as f:
                return json.load(f)
        if self.debug:
            self.logger.debug("No automation config found, using defaults")
        return {
            "global_settings": {
                "min_days_between_emails": 30,
                "max_emails_per_month": 3,
                "campaign_priority": ["level_up", "dormant", "new"]
            },
            "campaigns": {}
        }
        
    def _load_or_create_customer_info(self) -> Dict:
        """Load existing customer_info.json or create new one."""
        if self.customer_info_path.exists():
            # if self.debug:
            #     self.logger.debug(f"Loading existing customer info from {self.customer_info_path}")
            with open(self.customer_info_path, 'r') as f:
                data = json.load(f)
                if 'customers' not in data:
                    data['customers'] = []
                return data
        if self.debug:
            self.logger.debug("Creating new customer info structure")
        return {"customers": []}
    
    def _save_customer_info(self):
        """Save customer_info to JSON file."""
        if self.debug:
            self.logger.debug(f"Saving customer info to {self.customer_info_path}")
        with open(self.customer_info_path, 'w') as f:
            json.dump(self.customer_info, f, indent=2)
            
    def _get_latest_customer_profiles(self) -> pd.DataFrame:
        """Get the most recent customer profiles CSV file."""
        if self.debug:
            self.logger.debug(f"Searching for customer profiles in {self.historical_data_dir}")
            self.logger.debug(f"Directory exists: {self.historical_data_dir.exists()}")
            if self.historical_data_dir.exists():
                self.logger.debug(f"Directory contents: {list(self.historical_data_dir.iterdir())}")
        
        csv_files = list(self.historical_data_dir.glob("customer_profiles_*.csv"))
        if not csv_files:
            raise FileNotFoundError(f"No customer profiles CSV files found in {self.historical_data_dir}")
            
        # Sort by filename (which includes date) and get most recent
        latest_file = sorted(csv_files)[-1]
        if self.debug:
            self.logger.debug(f"Selected latest file: {latest_file}")
            self.logger.debug(f"File exists: {latest_file.exists()}")
            self.logger.debug(f"File size: {latest_file.stat().st_size} bytes")
        
        # Read and validate CSV
        df = pd.read_csv(latest_file)
        if self.debug:
            self.logger.debug(f"CSV Headers: {list(df.columns)}")
            self.logger.debug(f"Number of rows: {len(df)}")
        
        return df
    
    def _determine_campaign_eligibility(self, customer_data: Dict) -> Optional[str]:
        """
        Determine which campaign a customer is eligible for.
        
        Args:
            customer_data: Dictionary containing customer information
            
        Returns:
            str: Campaign name ('new', 'dormant', 'level_up') or None if not eligible
        """
        if not customer_data:
            return None
            
        # New customer check - based on segment
        if customer_data.get('segment') == 'New':
            if self.debug:
                self.logger.debug(f"Customer {customer_data.get('emailAddress')} is new")
            return 'new'
            
        # Dormant customer check
        last_order_date = customer_data.get('lastOrderDate')
        if last_order_date:
            try:
                # Handle both string and float date formats
                if isinstance(last_order_date, float):
                    if self.debug:
                        self.logger.debug(f"Skipping float date for customer {customer_data.get('emailAddress')}: {last_order_date}")
                    return None
                    
                # Try parsing the date string
                if isinstance(last_order_date, str):
                    # Handle ISO format with timezone
                    if '+' in last_order_date:
                        last_order = datetime.strptime(last_order_date.split('+')[0], '%Y-%m-%d %H:%M:%S')
                    else:
                        last_order = datetime.strptime(last_order_date, '%Y-%m-%d')
                        
                    days_since_order = (datetime.now() - last_order).days
                    dormant_period = self.automation_config['campaigns']['dormant']['dormant_period_days']
                    if days_since_order >= dormant_period:
                        if self.debug:
                            self.logger.debug(f"Customer {customer_data.get('emailAddress')} is dormant (last order: {days_since_order} days ago)")
                        return 'dormant'
            except ValueError as e:
                if self.debug:
                    self.logger.debug(f"Invalid last order date format for customer {customer_data.get('emailAddress')}: {last_order_date} - {str(e)}")
                
        # Level up check
        amount_to_next = customer_data.get('amountToNextDiscountLevel')
        if amount_to_next is not None and amount_to_next > 0:
            threshold = self.automation_config['campaigns']['level_up']['amount_to_next_level_threshold']
            if amount_to_next <= threshold:
                if self.debug:
                    self.logger.debug(f"Customer {customer_data.get('emailAddress')} is eligible for level up (${amount_to_next} to next level)")
                return 'level_up'
            
        if self.debug:
            self.logger.debug(f"Customer {customer_data.get('emailAddress')} is not eligible for any campaign")
        return None
    
    def is_eligible_for_email(self, customer: Dict, campaign: str) -> bool:
        """
        Check if customer is eligible to receive an email for a specific campaign.
        
        Args:
            customer: Customer data dictionary
            campaign: Campaign name
            
        Returns:
            bool: True if eligible, False otherwise
        """
        # Check if customer is paused
        if customer.get('is_paused'):
            # Check if there's a resume date and if it's passed
            resume_date = customer.get('resume_eligibility_date')
            if resume_date:
                try:
                    resume = datetime.strptime(resume_date, '%Y-%m-%d')
                    if datetime.now() < resume:
                        return False
                except ValueError:
                    pass
            else:
                return False
                
        # If never emailed, always eligible
        if not customer.get('last_email_date'):
            return True
            
        # Check if in follow-up sequence
        follow_up = customer.get('follow_up_sequence', {})
        if follow_up and follow_up.get('is_active'):
            # Only allow if it's the same campaign
            return follow_up.get('campaign') == campaign
            
        # Check global cooldown
        last_email_date = customer.get('last_email_date')
        if last_email_date:
            last_email = datetime.strptime(last_email_date, '%Y-%m-%d')
            days_since_email = (datetime.now() - last_email).days
            if days_since_email < self.automation_config['global_settings']['min_days_between_emails']:
                return False
                
        return True
    
    def should_interrupt_sequence(self, current_campaign: str, new_campaign: str) -> bool:
        """
        Check if new campaign should interrupt current follow-up sequence.
        
        Args:
            current_campaign: Current active campaign
            new_campaign: New campaign to check
            
        Returns:
            bool: True if should interrupt, False otherwise
        """
        priority = self.automation_config['global_settings']['campaign_priority']
        current_priority = priority.index(current_campaign) if current_campaign in priority else -1
        new_priority = priority.index(new_campaign) if new_campaign in priority else -1
        
        return new_priority > current_priority
    
    def update_customer_data(self):
        """
        Update customer_info.json with latest customer profiles data.
        """
        # Get latest customer profiles
        df = self._get_latest_customer_profiles()
        
        # Process each customer
        for _, row in df.iterrows():
            customer_data = row.to_dict()
            email = customer_data.get('emailAddress')
            
            if not email:
                continue
                
            # Convert NaN values to None and format dates
            for key, value in customer_data.items():
                if pd.isna(value):
                    customer_data[key] = None
                elif key == 'lastOrderDate' and value:
                    try:
                        # Handle ISO format with timezone
                        if '+' in value:
                            dt = datetime.strptime(value.split('+')[0], '%Y-%m-%d %H:%M:%S')
                        else:
                            dt = datetime.strptime(value, '%Y-%m-%d')
                        customer_data[key] = dt.strftime('%Y-%m-%d')
                    except (ValueError, TypeError):
                        if self.debug:
                            self.logger.debug(f"Invalid date format for {key}: {value}")
                        customer_data[key] = None
                
            # Find existing customer or create new entry
            existing_customer = next(
                (c for c in self.customer_info['customers'] if c['email'] == email),
                None
            )
            
            if existing_customer:
                # Update existing customer data
                existing_customer.update({
                    'last_updated': datetime.now().strftime('%Y-%m-%d'),
                    'fullName': customer_data.get('fullName'),
                    'segment': customer_data.get('segment'),
                    'customerType': customer_data.get('customerType'),
                    'total_orders': customer_data.get('total_orders'),
                    'top_product': customer_data.get('top_product'),
                    'amountToNextDiscountLevel': customer_data.get('amountToNextDiscountLevel'),
                    'currentPurchasePeriodVolume': customer_data.get('currentPurchasePeriodVolume'),
                    'nextDiscountLevel': customer_data.get('nextDiscountLevel'),
                    'lastOrderDate': customer_data.get('lastOrderDate')
                })
            else:
                # Create new customer entry
                new_customer = {
                    'email': email,
                    'last_updated': datetime.now().strftime('%Y-%m-%d'),
                    'last_email_date': None,
                    'last_campaign': None,
                    'fullName': customer_data.get('fullName'),
                    'segment': customer_data.get('segment'),
                    'customerType': customer_data.get('customerType'),
                    'total_orders': customer_data.get('total_orders'),
                    'top_product': customer_data.get('top_product'),
                    'amountToNextDiscountLevel': customer_data.get('amountToNextDiscountLevel'),
                    'currentPurchasePeriodVolume': customer_data.get('currentPurchasePeriodVolume'),
                    'nextDiscountLevel': customer_data.get('nextDiscountLevel'),
                    'lastOrderDate': customer_data.get('lastOrderDate'),
                    'email_history': [],
                    'follow_up_sequence': None,
                    # New fields for response tracking
                    'has_responded': False,
                    'response_date': None,
                    'response_campaign': None,
                    'is_paused': False,
                    'pause_reason': None,
                    'pause_date': None,
                    'resume_eligibility_date': None
                }
                self.customer_info['customers'].append(new_customer)
        
        # Save updated customer info
        self._save_customer_info()
        
    def get_eligible_customers(self, campaign: str) -> List[Dict]:
        """
        Get customers eligible for a specific campaign.
        
        Args:
            campaign: Campaign name ('new', 'dormant', 'level_up')
            
        Returns:
            List of eligible customer dictionaries
        """
        if campaign not in self.automation_config['campaigns']:
            if self.debug:
                self.logger.debug(f"No config found for {campaign} campaign")
            return []
            
        eligible_customers = []
        
        for customer in self.customer_info.get('customers', []):
            # Skip invalid customers
            if not customer or not isinstance(customer, dict):
                if self.debug:
                    self.logger.debug(f"Skipping invalid customer entry: {customer}")
                continue
                
            # Skip customers without required fields
            if not customer.get('email') or not customer.get('segment'):
                if self.debug:
                    self.logger.debug(f"Skipping customer with missing required fields: {customer.get('email', 'NO_EMAIL')}")
                continue
                
            # Check if customer is eligible for this campaign
            if self._determine_campaign_eligibility(customer) != campaign:
                if self.debug:
                    self.logger.debug(f"Customer {customer.get('email')} not eligible for {campaign} campaign")
                continue
                
            # Check if customer is eligible for email
            if not self.is_eligible_for_email(customer, campaign):
                if self.debug:
                    self.logger.debug(f"Customer {customer.get('email')} not eligible for email in {campaign} campaign")
                continue
                
            # Check if we should interrupt current follow-up sequence
            follow_up = customer.get('follow_up_sequence', {})
            if follow_up and follow_up.get('is_active'):
                current_campaign = follow_up.get('campaign')
                if current_campaign and not self.should_interrupt_sequence(current_campaign, campaign):
                    if self.debug:
                        self.logger.debug(f"Customer {customer.get('email')} has active follow-up sequence for {current_campaign}")
                    continue
                
            eligible_customers.append(customer)
            
        if self.debug:
            self.logger.debug(f"Found {len(eligible_customers)} eligible customers for {campaign} campaign")
            
        return eligible_customers
        
    def update_email_history(self, email: str, campaign: str, template: str):
        """
        Update customer's email history after sending an email.
        
        Args:
            email: Customer's email address
            campaign: Campaign name
            template: Template used
        """
        customer = next(
            (c for c in self.customer_info['customers'] if c['email'] == email),
            None
        )
        
        if customer:
            # Update last email date and campaign
            customer['last_email_date'] = datetime.now().strftime('%Y-%m-%d')
            customer['last_campaign'] = campaign
            
            # Add to email history
            customer['email_history'].append({
                'campaign': campaign,
                'template': template,
                'sent_at': datetime.now().strftime('%Y-%m-%d')
            })
            
            # Initialize follow-up sequence
            campaign_config = self.automation_config['campaigns'][campaign]
            customer['follow_up_sequence'] = {
                'campaign': campaign,
                'started_at': datetime.now().strftime('%Y-%m-%d'),
                'follow_up_count': 0,
                'last_follow_up': None,
                'is_active': True,
                'sequence': campaign_config['follow_up_sequence']
            }
            
            self._save_customer_info()
            
    def update_follow_up(self, email: str, template: str):
        """
        Update customer's follow-up sequence after sending a follow-up.
        
        Args:
            email: Customer's email address
            template: Template used
        """
        customer = next(
            (c for c in self.customer_info['customers'] if c['email'] == email),
            None
        )
        
        if customer and customer.get('follow_up_sequence', {}).get('is_active'):
            customer['follow_up_sequence']['follow_up_count'] += 1
            customer['follow_up_sequence']['last_follow_up'] = datetime.now().strftime('%Y-%m-%d')
            
            # Add to email history
            customer['email_history'].append({
                'campaign': customer['follow_up_sequence']['campaign'],
                'template': template,
                'sent_at': datetime.now().strftime('%Y-%m-%d')
            })
            
            # Check if sequence is complete
            sequence = customer['follow_up_sequence']['sequence']
            if customer['follow_up_sequence']['follow_up_count'] >= len(sequence):
                customer['follow_up_sequence']['is_active'] = False
            
            self._save_customer_info()
            
    def cancel_follow_up_sequence(self, email: str):
        """
        Cancel a customer's active follow-up sequence.
        
        Args:
            email: Customer's email address
        """
        customer = next(
            (c for c in self.customer_info['customers'] if c['email'] == email),
            None
        )
        
        if customer and customer.get('follow_up_sequence', {}).get('is_active'):
            customer['follow_up_sequence']['is_active'] = False
            self._save_customer_info()

    def mark_customer_responded(self, email: str, campaign: str, pause_duration_days: int = None):
        """
        Mark a customer as having responded to a campaign.
        
        Args:
            email: Customer's email address
            campaign: Campaign they responded to
            pause_duration_days: Optional number of days to pause automated emails
        """
        customer = next(
            (c for c in self.customer_info['customers'] if c['email'] == email),
            None
        )
        
        if customer:
            now = datetime.now()
            customer['has_responded'] = True
            customer['response_date'] = now.strftime('%Y-%m-%d')
            customer['response_campaign'] = campaign
            
            # If pause duration specified, set resume date
            if pause_duration_days:
                resume_date = now + timedelta(days=pause_duration_days)
                customer['resume_eligibility_date'] = resume_date.strftime('%Y-%m-%d')
            
            # Cancel any active follow-up sequence
            if customer.get('follow_up_sequence', {}).get('is_active'):
                self.cancel_follow_up_sequence(email)
            
            self._save_customer_info()
            
    def pause_customer_emails(self, email: str, reason: str, pause_duration_days: int = None):
        """
        Pause automated emails for a customer.
        
        Args:
            email: Customer's email address
            reason: Reason for pausing (e.g., 'responded', 'manual_pause')
            pause_duration_days: Optional number of days to pause
        """
        customer = next(
            (c for c in self.customer_info['customers'] if c['email'] == email),
            None
        )
        
        if customer:
            now = datetime.now()
            customer['is_paused'] = True
            customer['pause_reason'] = reason
            customer['pause_date'] = now.strftime('%Y-%m-%d')
            
            # If pause duration specified, set resume date
            if pause_duration_days:
                resume_date = now + timedelta(days=pause_duration_days)
                customer['resume_eligibility_date'] = resume_date.strftime('%Y-%m-%d')
            
            # Cancel any active follow-up sequence
            if customer.get('follow_up_sequence', {}).get('is_active'):
                self.cancel_follow_up_sequence(email)
            
            self._save_customer_info()
            
    def resume_customer_emails(self, email: str):
        """
        Resume automated emails for a customer.
        
        Args:
            email: Customer's email address
        """
        customer = next(
            (c for c in self.customer_info['customers'] if c['email'] == email),
            None
        )
        
        if customer:
            customer['is_paused'] = False
            customer['pause_reason'] = None
            customer['pause_date'] = None
            customer['resume_eligibility_date'] = None
            self._save_customer_info()

if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Test CustomerDataManager functionality')
    parser.add_argument('--debug', action='store_true', help='Enable debug logging')
    args = parser.parse_args()
    
    # Get the project root directory (one level up from models)
    project_root = Path(__file__).parent.parent.parent
    
    print("\n🔍 Path Information:")
    print(f"Current file: {__file__}")
    print(f"Project root: {project_root}")
    print(f"Models directory: {project_root / 'email_automation' / 'models'}")
    print(f"Data directory: {project_root / 'data'}")
    print(f"Historical data directory: {project_root / 'data' / 'historical_data'}")
    print(f"Campaigns directory: {project_root / 'email_automation' / 'campaigns'}")
    
    # Initialize the manager with the project root and debug flag
    manager = CustomerDataManager(debug=args.debug)
    
    print("\n🔄 Updating customer data from latest profiles...")
    try:
        manager.update_customer_data()
        print("✅ Customer data updated successfully!")
        
        # Test getting eligible customers for each campaign
        for campaign in ['new', 'dormant', 'level_up']:
            eligible = manager.get_eligible_customers(campaign)
            print(f"\n📊 Eligible customers for {campaign} campaign: {len(eligible)}")
            
            if eligible:
                print("\nSample customer:")
                sample = eligible[0]
                print(f"Email: {sample['email']}")
                print(f"Name: {sample['fullName']}")
                print(f"Customer Type: {sample['customerType']}")
                print(f"Last Order Date: {sample.get('lastOrderDate', 'N/A')}")
                print(f"Amount to Next Level: ${sample.get('amountToNextDiscountLevel', 0)}")
                
        # Test email history update
        if eligible:
            test_email = eligible[0]['email']
            print(f"\n📧 Testing email history update for {test_email}")
            manager.update_email_history(test_email, 'new', 'intro_email')
            
            # Verify the update
            customer = next(
                (c for c in manager.customer_info['customers'] if c['email'] == test_email),
                None
            )
            if customer:
                print("\nUpdated customer info:")
                print(f"Last email date: {customer['last_email_date']}")
                print(f"Last campaign: {customer['last_campaign']}")
                print(f"Email history count: {len(customer['email_history'])}")
                print(f"Follow-up sequence active: {customer['follow_up_sequence']['is_active']}")
                
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        if args.debug:
            import traceback
            print("\nDetailed error information:")
            traceback.print_exc()
        
    print("\n✨ Test complete!") 