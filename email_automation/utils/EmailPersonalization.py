import json
import sys
from pathlib import Path
from typing import Dict, Optional
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))
from clients.OpenAIClient import OpenAIClient


class EmailPersonalization:
    """
    Handles generation of personalized content for email campaigns using OpenAI.
    Integrates customer data with campaign configs to create personalized recommendations.
    """

    def __init__(self, base_dir: Path = None):
        """
        Initialize the personalization handler.
        
        Args:
            base_dir: Base path to project root
        """
        self.base_dir = base_dir or Path.cwd()
        self.openai_client = OpenAIClient(base_dir=self.base_dir)
        
        # Set up paths
        self.campaigns_dir = self.base_dir / "email_automation" / "campaigns"
        self.config_dir = self.base_dir / "email_automation" / "config"

    def load_campaign_config(self, campaign_name: str) -> Dict:
        """Load campaign configuration from the config directory."""
        config_path = self.config_dir / "campaign_config.json"
        if not config_path.exists():
            raise FileNotFoundError(f"Campaign config not found: {config_path}")
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def load_personalization_prompt(self, campaign_name: str) -> str:
        """Load personalization prompt from campaign's prompt_templates directory."""
        # Get prompt template name from config
        config = self.load_campaign_config(campaign_name)
        prompt_template = config.get("prompt_template", "recommendation.txt")
        
        prompt_path = self.campaigns_dir / campaign_name / "prompt_templates" / prompt_template
        if not prompt_path.exists():
            raise FileNotFoundError(f"Personalization prompt not found: {prompt_path}")
        return prompt_path.read_text(encoding="utf-8")

    def prepare_personalization_data(self, customer_data: Dict, campaign_name: str) -> Dict[str, str]:
        """
        Prepare data for personalization by combining customer data with campaign config.
        
        Args:
            customer_data: Dictionary containing customer information
            campaign_name: Name of the campaign ('new', 'dormant', 'level_up')
            
        Returns:
            Dictionary with all data needed for personalization
        """
        # Load campaign config
        config = self.load_campaign_config(campaign_name)
        
        # Get recommended products from config
        recommended_products = config.get("recommended_products", [])
        if not recommended_products:
            raise ValueError(f"No recommended products found in campaign config")
            
        # For level_up campaign, find product that gets them closest to next level
        if campaign_name == 'level_up':
            amount_to_next = float(customer_data.get('amountToNextDiscountLevel', 0))
            best_product = min(recommended_products, 
                             key=lambda p: abs(float(p['price']) - amount_to_next))
            recommended_product = best_product
        else:
            # Select first product as default recommendation
            recommended_product = recommended_products[0]
        
        # Format last order date
        last_order_date = customer_data.get('lastOrderDate', '')
        if last_order_date and last_order_date != 'NaN' and last_order_date != 'null':
            try:
                dt = datetime.strptime(last_order_date, "%Y-%m-%d %H:%M:%S")
                last_order_date = dt.strftime("%B %d, %Y")
            except:
                last_order_date = "recently"
        else:
            last_order_date = "recently"
        
        # Calculate current discount level (5% less than next level)
        next_discount = customer_data.get('nextDiscountLevel')
        if next_discount is None:
            next_discount = 25.0  # Default next discount level
        else:
            next_discount = float(next_discount)
        current_discount = max(0, next_discount - 5)
        
        # Format currency values
        def format_currency(amount):
            try:
                return f"${float(amount):,.2f}"
            except:
                return str(amount)
        
        # Prepare base personalization data
        personalization_data = {
            'first_name': customer_data.get('first_name', ''),
            'last_name': customer_data.get('last_name', ''),
            'amount_to_next_level': format_currency(customer_data.get('amountToNextDiscountLevel', '0')),
            'current_discount': f"{current_discount}%",
            'next_discount': f"{next_discount}%",
            'last_order_date': last_order_date,
            
            # Product information
            'recommended_product': recommended_product['name'],
            'recommended_product_description': recommended_product['description'],
            'recommended_product_benefits': ', '.join(recommended_product['benefits']),
            'recommended_product_price': format_currency(recommended_product['price']),
            
            # Contact information
            'your_name': config['contact_info']['name'],
            'your_contact_info': f"Email: {config['contact_info']['email']} | Phone: {config['contact_info']['phone']}"
        }
        
        return personalization_data

    def generate_personalization(self, customer_data: Dict, campaign_name: str) -> str:
        """
        Generate personalized content for an email using OpenAI.
        
        Args:
            customer_data: Dictionary containing customer information
            campaign_name: Name of the campaign ('new', 'dormant', 'level_up')
            
        Returns:
            Generated personalization text
        """
        try:
            # Prepare data for personalization
            personalization_data = self.prepare_personalization_data(customer_data, campaign_name)
            
            # Generate personalization using OpenAI
            return self.openai_client.generate_personalization(campaign_name, personalization_data)
            
        except Exception as e:
            print(f"❌ Error generating personalization: {e}")
            return "We're excited to have you as a customer and look forward to helping you achieve your health and wellness goals!"


if __name__ == "__main__":
    # Test personalization generation
    from utils.EmailTemplate import EmailTemplate
    
    # Load sample customer data
    customer_data = {
        "first_name": "John",
        "last_name": "Doe",
        "email": "john.doe@example.com",
        "customer_type": "PC",
        "total_orders": "2",
        "top_product": "Spark Energy Drink",
        "amountToNextDiscountLevel": "250.00",
        "nextDiscountLevel": "25.00",
        "lastOrderDate": "2025-05-15"
    }
    
    # Test each campaign type
    for campaign in ['new', 'dormant', 'level_up']:
        print(f"\n🧪 Testing {campaign} campaign personalization:")
        try:
            personalizer = EmailPersonalization()
            result = personalizer.generate_personalization(customer_data, campaign)
            print("\n📌 Generated Personalization:")
            print(result)
        except Exception as e:
            print(f"❌ Error: {e}")
