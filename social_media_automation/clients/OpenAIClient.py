import os
import re
import json
import logging
from pathlib import Path
from openai import OpenAI

class OpenAIClient:
    """
    Handles OpenAI interaction for generating social media scripts using campaign prompts.
    """

    def __init__(self, base_dir: Path = None, model: str = "gpt-3.5-turbo", debug: bool = False):
        self.api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("OPENAI_API_KEY is not set.")

        self.client = OpenAI(api_key=self.api_key)
        self.base_dir = base_dir or Path.cwd()
        self.model = model
        self.debug = debug

        if debug:
            logging.basicConfig(level=logging.DEBUG)
            self.logger = logging.getLogger(__name__)
            self.logger.debug("Initialized OpenAIClient for Social Media")

        self.config_dir = self.base_dir / "social_media_automation" / "config"
        self.campaigns_dir = self.base_dir / "social_media_automation" / "campaigns"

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

