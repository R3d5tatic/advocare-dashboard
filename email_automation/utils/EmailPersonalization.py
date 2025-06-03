import json
import logging
import sys
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))
from clients.OpenAIClient import OpenAIClient


class EmailPersonalization:
    """
    Handles AI-powered personalization of email content.
    Uses product recommendations and customer data to generate personalized content.
    """

    def __init__(self, base_dir: Path = None):
        """
        Initialize the personalization handler.
        
        Args:
            base_dir: Base path to project root
        """
        if base_dir is None:
            base_dir = Path.cwd()
            
        # Set up paths
        self.products_path = base_dir / "data" / "products.json"
        
        # Validate products file exists
        if not self.products_path.exists():
            raise FileNotFoundError(f"Products data not found: {self.products_path}")
            
        # Load products data
        with self.products_path.open() as f:
            self.products = json.load(f)
            
        # Initialize logger
        self.logger = logging.getLogger(__name__)
        
    def generate_personalization(self, template_data: Dict[str, Any], campaign_name: str) -> str:
        """
        Generate personalized content based on template data and campaign.
        
        Args:
            template_data: Dictionary containing template variables
            campaign_name: Name of the campaign
            
        Returns:
            Personalized content as string
        """
        try:
            # Get recommended product from template data
            product_name = template_data.get('recommended_product')
            product_description = template_data.get('product_description')
            product_price = template_data.get('product_price')
            product_benefits = template_data.get('product_benefits')
            
            if not all([product_name, product_description, product_price, product_benefits]):
                self.logger.error("Missing product information in template data")
                return "We're excited to have you as a customer and look forward to helping you achieve your health and wellness goals!"
            
            # Generate personalized content based on campaign type
            if campaign_name == 'new':
                return self._generate_new_customer_content(template_data, product_name, product_description, product_price, product_benefits)
            elif campaign_name == 'dormant':
                return self._generate_dormant_customer_content(template_data, product_name, product_description, product_price, product_benefits)
            elif campaign_name == 'level_up':
                return self._generate_level_up_content(template_data, product_name, product_description, product_price, product_benefits)
            else:
                return "We're excited to have you as a customer and look forward to helping you achieve your health and wellness goals!"
                
        except Exception as e:
            self.logger.error(f"Error generating personalization: {str(e)}")
            return "We're excited to have you as a customer and look forward to helping you achieve your health and wellness goals!"
            
    def _generate_new_customer_content(self, template_data: Dict[str, Any], product_name: str, product_description: str, product_price: str, product_benefits: str) -> str:
        """Generate content for new customers."""
        return f"I wanted to recommend {product_name} to complement your current purchase. {product_description} It's available for {product_price} and offers several benefits including {product_benefits}."
        
    def _generate_dormant_customer_content(self, template_data: Dict[str, Any], product_name: str, product_description: str, product_price: str, product_benefits: str) -> str:
        """Generate content for dormant customers."""
        return f"To help you get back on track, I'd recommend trying {product_name}. {product_description} It's available for {product_price} and offers several benefits including {product_benefits}."
        
    def _generate_level_up_content(self, template_data: Dict[str, Any], product_name: str, product_description: str, product_price: str, product_benefits: str) -> str:
        """Generate content for level up customers."""
        return f"To help you reach your next discount level, consider adding {product_name} to your order. {product_description} It's available for {product_price} and offers several benefits including {product_benefits}."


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
