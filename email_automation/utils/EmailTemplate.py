import os
import json
import sys
import streamlit as st

from pathlib import Path
from typing import Dict
from datetime import datetime
from dotenv import load_dotenv
import logging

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
        self.products_path = base_dir / "data" / "products.json"

        # Validate campaign structure
        if not self.email_template_dir.exists():
            raise FileNotFoundError(f"Email template folder missing: {self.email_template_dir}")
        if not self.prompt_template_dir.exists():
            raise FileNotFoundError(f"Prompt template folder missing: {self.prompt_template_dir}")
        if not self.config_path.exists():
            raise FileNotFoundError(f"Campaign config missing: {self.config_path}")
        if not self.products_path.exists():
            raise FileNotFoundError(f"Products data missing: {self.products_path}")

        # Load campaign config
        with self.config_path.open() as f:
            self.config = json.load(f)
            
        # Load products data
        with self.products_path.open() as f:
            self.products = json.load(f)
            
        # Initialize personalization handler
        self.personalizer = EmailPersonalization(base_dir=base_dir)

        # Initialize logger
        self.logger = logging.getLogger(__name__)
        self.debug = os.getenv('DEBUG', 'False') == 'True'

    def _format_name(self, name: str) -> str:
        """
        Properly format a name to title case, handling edge cases.
        
        Args:
            name: Raw name string (could be in various formats)
            
        Returns:
            Properly title-cased name
        """
        if not name or name.strip() == "":
            return ""
        
        # Clean up the name
        name = name.strip()
        
        # Handle common edge cases
        # Convert to lowercase first to normalize
        name_lower = name.lower()
        
        # Apply title case
        name_title = name_lower.title()
        
        # Handle special cases for common prefixes/suffixes
        # List of words that should remain lowercase when not at the start
        lowercase_words = ['de', 'da', 'do', 'das', 'dos', 'van', 'von', 'der', 'den', 'del', 'della', 'di', 'du', 'le', 'la', 'mac', 'mc', 'o\'', 'd\'', 'l\'']
        
        # Split into words
        words = name_title.split()
        
        # Process each word
        for i, word in enumerate(words):
            # Keep first word as title case
            if i == 0:
                continue
                
            # Check if word should be lowercase
            word_lower = word.lower()
            if word_lower in lowercase_words:
                words[i] = word_lower
            # Handle contractions and possessives
            elif "'" in word_lower:
                # Keep the part after apostrophe lowercase if it's a common pattern
                if word_lower.endswith("'s") or word_lower.endswith("'t") or word_lower.endswith("'re") or word_lower.endswith("'ll"):
                    words[i] = word_lower
        
        return " ".join(words)

    def load_template(self, template_name: str, template_type: str = "email") -> Dict[str, str]:
        """
        Loads a template file from either email or prompt folder.
        
        Args:
            template_name: Name of the template file (e.g., 'intro_email.txt')
            template_type: Either 'email' or 'prompt'
            
        Returns:
            Dictionary containing 'subject' and 'body' for email templates,
            or just the content for prompt templates
        """
        folder = self.email_template_dir if template_type == "email" else self.prompt_template_dir
        path = folder / template_name
        if not path.exists():
            raise FileNotFoundError(f"Template not found: {path}")
            
        content = path.read_text(encoding="utf-8")
        
        if template_type == "email":
            # Split content into subject and body
            parts = content.split('\n', 1)
            if len(parts) != 2:
                raise ValueError(f"Invalid email template format in {template_name}. Must start with 'Subject: '")
                
            subject = parts[0].strip()
            if not subject.startswith('Subject: '):
                raise ValueError(f"Invalid email template format in {template_name}. Must start with 'Subject: '")
                
            return {
                'subject': subject[9:].strip(),  # Remove 'Subject: ' prefix
                'body': parts[1].strip()
            }
        else:
            return content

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

    def get_recommended_product(self, customer_data: Dict) -> Dict:
        """
        Get a recommended product based on customer data.
        Currently returns the first product as default, but can be enhanced with more sophisticated logic.
        
        Args:
            customer_data: Customer data dictionary
            
        Returns:
            Dictionary containing product information
        """
        if not self.products:
            return {
                'name': 'our products',
                'description': 'our amazing products',
                'price': 0.00,
                'benefits': []
            }
            
        # For now, return the first product as default
        # This can be enhanced with more sophisticated product selection logic
        return self.products[0]

    def prepare_template_data(self, customer_data: Dict) -> Dict[str, str]:
        """Prepare and format template data from customer info."""
        if self.debug:
            self.logger.debug("\n=== Preparing Template Data ===")
            self.logger.debug(f"Raw customer data: {json.dumps(customer_data, indent=2)}")
        
        # Split name and handle empty cases with proper title casing
        name_parts = customer_data['fullName'].split(',')
        first_name = self._format_name(name_parts[0].strip() if name_parts else "")
        last_name = self._format_name(name_parts[1].strip() if len(name_parts) > 1 else "")
        
        if self.debug:
            self.logger.debug(f"Processed name: first_name='{first_name}', last_name='{last_name}'")

        # Format dates
        last_order_date = self.format_date(customer_data.get('lastOrderDate', ''))
        if self.debug:
            self.logger.debug(f"Formatted last_order_date: {last_order_date}")
        
        # Format currency values
        amount_to_next = self.format_currency(customer_data.get('amountToNextDiscountLevel', 0))
        if self.debug:
            self.logger.debug(f"Formatted amount_to_next: {amount_to_next}")

        # Calculate current discount (5% less than next level)
        next_discount_value = customer_data.get('nextDiscountLevel')
        if next_discount_value is None:
            next_discount_value = 25.0  # Default next discount level
            if self.debug:
                self.logger.debug("Using default next_discount_value: 25.0")
        else:
            try:
                next_discount_value = float(next_discount_value)
                if self.debug:
                    self.logger.debug(f"Parsed next_discount_value: {next_discount_value}")
            except (ValueError, TypeError):
                next_discount_value = 25.0  # Default if conversion fails
                if self.debug:
                    self.logger.debug("Failed to parse next_discount_value, using default: 25.0")
        
        current_discount = max(0, next_discount_value - 5)
        if self.debug:
            self.logger.debug(f"Calculated current_discount: {current_discount}")

        # Get recommended product
        recommended_product = self.get_recommended_product(customer_data)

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
            'your_contact_info': f"Email: {self.config['contact_info']['email']} | Phone: {self.config['contact_info']['phone']}",
            # Add level-related variables
            'current_level': f"{current_discount}%",
            'next_level': f"{next_discount_value}%",
            'discount': f"{current_discount}%",
            # Add product-related variables
            'top_product': customer_data.get('top_product', 'our products'),
            'recommended_product': recommended_product['name'],
            'product_description': recommended_product['description'],
            'product_price': self.format_currency(recommended_product['price']),
            'product_benefits': ', '.join(recommended_product['benefits'])
        }
        
        if self.debug:
            self.logger.debug("\nFinal template data:")
            self.logger.debug(json.dumps(template_data, indent=2))
            
        # Generate personalized content
        try:
            ai_recommendation = self.personalizer.generate_personalization(template_data, self.campaign_path.name)
            template_data['ai_product_recommendation'] = ai_recommendation
            if self.debug:
                self.logger.debug(f"\nGenerated AI recommendation: {ai_recommendation}")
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
        if self.debug:
            self.logger.debug("\n=== Filling Template ===")
            self.logger.debug("Original template:")
            self.logger.debug(template_text)
            self.logger.debug("\nReplacement data:")
            self.logger.debug(json.dumps(data, indent=2))
            
        result = template_text
        for key, value in data.items():
            # Convert None to empty string and ensure string type
            safe_value = str(value) if value is not None else ""
            placeholder = f"{{{{{key}}}}}"
            if placeholder in result:
                result = result.replace(placeholder, safe_value)
                if self.debug:
                    self.logger.debug(f"Replaced {placeholder} with '{safe_value}'")
                    
        if self.debug:
            self.logger.debug("\nFinal filled template:")
            self.logger.debug(result)
            
        return result

    def generate_email(self, template_name: str, data: Dict[str, str], template_type: str = "email") -> Dict[str, str]:
        """
        Loads and fills a template with the provided data.
        
        Args:
            template_name: Name of the template file
            data: Dictionary of key-value pairs to substitute
            template_type: Either 'email' or 'prompt'
            
        Returns:
            For email templates: Dictionary with 'subject' and 'body'
            For prompt templates: Generated content as string
        """
        template = self.load_template(template_name, template_type)
        
        if template_type == "email":
            return {
                'subject': self.fill_template(template['subject'], data),
                'body': self.fill_template(template['body'], data)
            }
        else:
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
                email = template_handler.generate_email(intro_template, template_data)
                print(f"\n✅ Successfully generated intro email")
                print("\n📝 Email Content Preview:")
                print("-" * 50)
                print(f"Subject: {email['subject']}")
                print("-" * 50)
                print(email['body'])
                print("-" * 50)
            except FileNotFoundError as e:
                print(f"❌ Error with intro email template: {e}")
                
            # Generate follow-up emails
            for i in range(1, 3):
                try:
                    follow_up = template_handler.generate_email(f'follow_up_{i}.txt', template_data)
                    print(f"\n✅ Successfully generated follow-up {i}")
                    print(f"Subject: {follow_up['subject']}")
                    print("-" * 50)
                    print(follow_up['body'])
                    print("-" * 50)
                except FileNotFoundError:
                    print(f"ℹ️ Follow-up {i} template not found (this may be expected)")
                    
        except Exception as e:
            print(f"❌ Error testing campaign: {e}")
