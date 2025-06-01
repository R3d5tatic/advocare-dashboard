import os
import logging
import streamlit as st

from openai import OpenAI
from utils.path_manager import path_manager

class OpenAIClient:
    """
    Handles OpenAI interaction for generating social media scripts using campaign prompts.
    """

    def __init__(self, model: str = "gpt-3.5-turbo-1106", debug: bool = False):
        self.api_key = st.secrets.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("OPENAI_API_KEY is not set.")

        self.client = OpenAI(api_key=self.api_key)
        self.model = model
        self.debug = debug

        if debug:
            logging.basicConfig(level=logging.DEBUG)
            self.logger = logging.getLogger(__name__)
            self.logger.debug("✅ Initialized OpenAIClient")

        # Replaced base_dir logic with path_manager
        self.config_dir = path_manager.get_social_media_path("config")
        self.campaigns_dir = path_manager.get_social_media_path("campaigns")

    def generate_script(self, campaign_name: str, prompt: str) -> str:
        """
        Send prompt to OpenAI and return the generated script.
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant creating short video scripts for social media content. Your tone is natural, friendly, and informative."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=300
            )

            result = response.choices[0].message.content.strip()

            if self.debug:
                self.logger.debug(f"Generated script for campaign: {campaign_name}")
                self.logger.debug(result)

            return result

        except Exception as e:
            error_msg = f"❌ Error generating script: {str(e)}"
            if self.debug:
                self.logger.error(error_msg)
            return "⚠️ Script generation failed. Please check your input and try again."
