import os
import json
import argparse
import re
import logging
import streamlit as st

from pathlib import Path
from typing import Dict, Optional, List
from openai import OpenAI


class OpenAIClient:
    """
    Handles interactions with OpenAI's chat models using the updated SDK (v1+).
    Supports JSON-based prompt templates with system/user roles and personalization.
    """

    def __init__(self, base_dir: Path = None, model: str = "gpt-4", debug: bool = False):
        """
        Initialize the OpenAI client.
        
        Args:
            base_dir: Base path to project root
            model: OpenAI model to use
            debug: Enable debug logging
        """
        self.api_key = st.secrets.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("OPENAI_API_KEY is not set in environment variables.")

        self.client = OpenAI(api_key=self.api_key)
        self.base_dir = base_dir or Path.cwd()
        self.model = model
        
        # Set up logging
        self.debug = debug
        if debug:
            logging.basicConfig(
                level=logging.INFO,
                format='%(asctime)s - [%(filename)s] - %(levelname)s - %(message)s'
            )
            self.logger = logging.getLogger(__name__)
            # Disable OpenAI debug logging
            logging.getLogger('openai').setLevel(logging.WARNING)
            logging.getLogger('httpx').setLevel(logging.WARNING)
            logging.getLogger('httpcore').setLevel(logging.WARNING)
            logging.getLogger('urllib3').setLevel(logging.WARNING)
            logging.getLogger('requests').setLevel(logging.WARNING)
        
        # Set up paths
        self.config_dir = self.base_dir / "email_automation" / "config"
        self.campaigns_dir = self.base_dir / "email_automation" / "campaigns"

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

    def validate_customer_data(self, customer_data: Dict[str, str]) -> List[str]:
        """
        Validate required customer data fields.
        
        Args:
            customer_data: Dictionary containing customer information
            
        Returns:
            List of missing required fields
        """
        required_fields = [
            'first_name',
            'recommended_product',
            'recommended_product_description',
            'recommended_product_benefits',
            'recommended_product_price'
        ]
        
        missing_fields = []
        for field in required_fields:
            if not customer_data.get(field):
                missing_fields.append(field)
                
        return missing_fields

    def generate_personalization(self, campaign_name: str, customer_data: Dict[str, str]) -> str:
        """
        Generate personalized content using OpenAI based on campaign config and customer data.
        
        Args:
            campaign_name: Name of the campaign ('new', 'dormant', 'level_up')
            customer_data: Dictionary containing customer information
            
        Returns:
            Generated personalization text
        """
        try:
            # Validate customer data
            missing_fields = self.validate_customer_data(customer_data)
            if missing_fields:
                raise ValueError(f"Missing required customer data fields: {', '.join(missing_fields)}")
            
            # Load campaign config
            config = self.load_campaign_config(campaign_name)
            
            # Load personalization prompt
            prompt_template = self.load_personalization_prompt(campaign_name)
            
            # Replace placeholders in prompt
            def replace_placeholders(template: str) -> str:
                for key, val in customer_data.items():
                    if isinstance(val, (list, dict)):
                        val = json.dumps(val)
                    template = template.replace(f"{{{{{key}}}}}", str(val))
                return template

            user_prompt = replace_placeholders(prompt_template)

            # Detect any unreplaced placeholders
            unfilled = re.findall(r"{{(.*?)}}", user_prompt)
            if unfilled:
                if self.debug:
                    self.logger.warning(f"Unfilled placeholders: {unfilled}")

            # Generate response
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system", 
                        "content": "You are a helpful assistant that generates personalized product recommendations for email campaigns. Focus on being warm, conversational, and helpful."
                    },
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=250,
            )
            
            result = response.choices[0].message.content.strip()
            
            if self.debug:
                self.logger.info(f"Generated personalization for {customer_data.get('first_name')} - {campaign_name}")
                
            return result
            
        except Exception as e:
            error_msg = f"Error generating personalization: {str(e)}"
            if self.debug:
                self.logger.error(error_msg)
            return "We're excited to have you as a customer and look forward to helping you achieve your health and wellness goals!"


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    parser = argparse.ArgumentParser(description="OpenAIClient Testing Utility")
    parser.add_argument("--campaign", type=str, required=True, choices=['new', 'dormant', 'level_up'],
                      help="Campaign to test")
    parser.add_argument("--test-customer", action="store_true",
                      help="Test with sample customer data")
    parser.add_argument("--debug", action="store_true",
                      help="Enable debug logging")
    args = parser.parse_args()

    client = OpenAIClient(debug=args.debug)

    if args.test_customer:
        # Sample customer data for testing
        sample_customer = {
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@example.com",
            "customer_type": "PC",
            "total_orders": "2",
            "top_product": "Spark Energy Drink",
            "amount_to_next_level": "$250.00",
            "next_discount_level": "25%",
            "last_purchase_date": "May 15, 2025",
            "recommended_product": "Spark Energy Drink",
            "recommended_product_description": "A refreshing energy drink with 21 vitamins and minerals",
            "recommended_product_benefits": "Supports mental focus, Provides physical energy, Low calories (45 per serving), No artificial ingredients",
            "recommended_product_price": "$49.95"
        }

        print(f"\n🧪 Testing personalization for {args.campaign} campaign:")
        try:
            result = client.generate_personalization(args.campaign, sample_customer)
            print("\n📌 Generated Personalization:\n", result)
        except Exception as e:
            print(f"❌ Error during test: {e}")
    else:
        print("⚠️  Please specify --test-customer to run a test.")
