import os
import json
import sys
from pathlib import Path
from typing import Dict, Optional
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add current directory to path for imports
sys.path.append(str(Path(__file__).parent))
from EmailPersonalization import EmailPersonalization


class EmailTemplate:
    """
    Fills email templates with personalized data from a campaign folder.
    Supports new, dormant, and level_up campaigns.
    """

    VALID_CAMPAIGNS = ['new', 'dormant', 'level_up']

    def __init__(self, campaign_name: str, base_dir: Path = None):
        """
        Args:
            campaign_name: Name of the campaign ('new', 'dormant', or 'level_up')
            base_dir: Base path to project root
        """
        if base_dir is None:
            base_dir = Path.cwd()

        if campaign_name not in self.VALID_CAMPAIGNS:
            raise ValueError(f"Invalid campaign name. Must be one of: {', '.join(self.VALID_CAMPAIGNS)}")

        # Ensure we're looking in the email_automation directory
        email_automation_dir = base_dir / "email_automation"
        if not email_automation_dir.exists():
            raise FileNotFoundError(f"Email automation directory not found: {email_automation_dir}")

        # Set up paths
        self.campaign_path = email_automation_dir / "campaigns" / campaign_name
        self.email_template_dir = self.campaign_path / "email_templates"
        self.prompt_template_dir = self.campaign_path / "prompt_templates"
        self.config_path = email_automation_dir / "config" / "campaign_config.json"

        # Validate campaign structure
        if not self.email_template_dir.exists():
            raise FileNotFoundError(f"Email template folder missing: {self.email_template_dir}")
        if not self.prompt_template_dir.exists():
            raise FileNotFoundError(f"Prompt template folder missing: {self.prompt_template_dir}")
        if not self.config_path.exists():
            raise FileNotFoundError(f"Campaign config missing: {self.config_path}")

        # Load campaign config
        with self.config_path.open() as f:
            self.config = json.load(f)
            
        # Initialize personalization handler
        self.personalizer = EmailPersonalization(base_dir=base_dir)

    def load_template(self, template_name: str, template_type: str = "email") -> str:
        """
        Loads a template file from either email or prompt folder.
        
        Args:
            template_name: Name of the template file (e.g., 'intro_email.txt')
            template_type: Either 'email' or 'prompt'
            
        Returns:
            Template content as string
        """
        folder = self.email_template_dir if template_type == "email" else self.prompt_template_dir
        path = folder / template_name
        if not path.exists():
            raise FileNotFoundError(f"Template not found: {path}")
        return path.read_text(encoding="utf-8")

    def format_date(self, date_str: str) -> str:
        """Format date string to a more readable format."""
        if not date_str or date_str == 'NaN' or date_str == 'null':
            return "recently"
        try:
            # Handle different date formats
            if '+' in date_str:  # ISO format with timezone
                date_str = date_str.split('+')[0]
            dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
            return dt.strftime("%B %d, %Y")
        except:
            return date_str

    def format_currency(self, amount: float) -> str:
        """Format number as currency."""
        if amount is None or amount == 'NaN' or amount == 'null':
            return "$0.00"
        try:
            return f"${float(amount):,.2f}"
        except:
            return str(amount)

    def prepare_template_data(self, customer_data: Dict) -> Dict[str, str]:
        """Prepare and format template data from customer info."""
        # Split name and handle empty cases
        name_parts = customer_data['fullName'].split(',')
        first_name = name_parts[0].strip() if name_parts else ""
        last_name = name_parts[1].strip() if len(name_parts) > 1 else ""

        # Format dates
        last_order_date = self.format_date(customer_data.get('lastOrderDate', ''))
        
        # Format currency values
        amount_to_next = self.format_currency(customer_data.get('amountToNextDiscountLevel', 0))

        # Calculate current discount (5% less than next level)
        next_discount_value = float(customer_data.get('nextDiscountLevel', 0))
        current_discount = max(0, next_discount_value - 5)

        # Prepare base template data
        template_data = {
            'first_name': first_name,
            'last_name': last_name,
            'email': customer_data.get('email', ''),
            'amount_to_next_level': amount_to_next,
            'current_discount': f"{current_discount}%",
            'next_discount': f"{next_discount_value}%",
            'last_order_date': last_order_date,
            'your_name': self.config['contact_info']['name'],
            'your_contact_info': f"Email: {self.config['contact_info']['email']} | Phone: {self.config['contact_info']['phone']}"
        }
            
        # Generate personalized content
        try:
            ai_recommendation = self.personalizer.generate_personalization(template_data, self.campaign_path.name)
            template_data['ai_product_recommendation'] = ai_recommendation
        except Exception as e:
            print(f"⚠️  Warning: Could not generate AI recommendation: {e}")
            template_data['ai_product_recommendation'] = "We're excited to have you as a customer and look forward to helping you achieve your health and wellness goals!"

        return template_data

    def fill_template(self, template_text: str, data: Dict[str, str]) -> str:
        """
        Replaces placeholders like {{first_name}} in the template with actual values.
        Ensures all values are properly converted to strings and handles None values.
        
        Args:
            template_text: The template content
            data: Dictionary of key-value pairs to substitute
            
        Returns:
            Filled template as string
        """
        for key, value in data.items():
            # Convert None to empty string and ensure string type
            safe_value = str(value) if value is not None else ""
            template_text = template_text.replace(f"{{{{{key}}}}}", safe_value)
        return template_text

    def generate_email(self, template_name: str, data: Dict[str, str], template_type: str = "email") -> str:
        """
        Loads and fills a template with the provided data.
        
        Args:
            template_name: Name of the template file
            data: Dictionary of key-value pairs to substitute
            template_type: Either 'email' or 'prompt'
            
        Returns:
            Generated email content as string
        """
        template = self.load_template(template_name, template_type)
        return self.fill_template(template, data)

    def get_available_templates(self, template_type: str = "email") -> list:
        """
        Get list of available templates for the campaign.
        
        Args:
            template_type: Either 'email' or 'prompt'
            
        Returns:
            List of template filenames
        """
        folder = self.email_template_dir if template_type == "email" else self.prompt_template_dir
        return [f.name for f in folder.glob("*.txt")]

    def select_intro_template(self, customer_data: Dict) -> str:
        """Select appropriate intro template based on customer data."""
        if self.campaign_path.name == 'new':
            # For new customers, check if they have a purchase
            top_product = customer_data.get('top_product', '')
            if not top_product or top_product == 'NaN' or top_product == 'null':
                return 'intro_no_purchase.txt'
        return 'intro_email.txt'


if __name__ == "__main__":
    # Test email template generation with customer data
    base_dir = Path.cwd()
    
    # Load customer data
    customer_data_path = base_dir / "data" / "customer_info.json"
    if not customer_data_path.exists():
        print(f"❌ Customer data not found at: {customer_data_path}")
        exit(1)
        
    with customer_data_path.open() as f:
        customer_data = json.load(f)
    
    # Get first three customers
    test_customers = customer_data['customers'][:3]
    
    print("\n🔍 Testing email template generation with first three customers:")
    
    for customer in test_customers:
        print(f"\n📧 Testing with customer: {customer['fullName']} ({customer['email']})")
        print(f"Segment: {customer['segment']}")
        
        # Determine campaign type based on customer segment and data
        campaign = 'new'
        if customer['segment'] == 'Active':
            if customer.get('lastOrderDate'):
                campaign = 'dormant'
            if customer.get('amountToNextDiscountLevel', 0) < 100:
                campaign = 'level_up'
        
        print(f"Using campaign: {campaign}")
        
        try:
            # Initialize email template handler
            template_handler = EmailTemplate(campaign, base_dir=base_dir)
            
            # Print available templates
            print("\n📝 Available templates:")
            for template in template_handler.get_available_templates():
                print(f"- {template}")
            
            # Prepare template data
            template_data = template_handler.prepare_template_data(customer)
            
            # Select appropriate intro template
            intro_template = template_handler.select_intro_template(customer)
            print(f"\nUsing intro template: {intro_template}")
            
            # Generate intro email
            try:
                email_content = template_handler.generate_email(intro_template, template_data)
                print(f"\n✅ Successfully generated intro email")
                print("\n📝 Email Content Preview:")
                print("-" * 50)
                print(email_content)
                print("-" * 50)
            except FileNotFoundError as e:
                print(f"❌ Error with intro email template: {e}")
                
            # Generate follow-up emails
            for i in range(1, 3):
                try:
                    follow_up_content = template_handler.generate_email(f'follow_up_{i}.txt', template_data)
                    print(f"✅ Successfully generated follow-up {i}")
                except FileNotFoundError:
                    print(f"ℹ️ Follow-up {i} template not found (this may be expected)")
                    
        except Exception as e:
            print(f"❌ Error testing campaign: {e}")
