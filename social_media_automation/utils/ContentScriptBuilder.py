import logging
import json

from pathlib import Path # TO-DO: Change to wills path finder

class ContentScriptBuilder:
    def __init__(self, base_dir: Path = None, debug: bool = False):
        self.base_dir = base_dir or Path.cwd()
        self.debug = debug
        self.prompts_dir = self.base_dir / "social_media_automation" / "campaigns"

        if debug:
            logging.basicConfig(level=logging.DEBUG)
            self.logger = logging.getLogger(__name__)
            self.logger.debug("Initialized Content_dataScriptBuilder")

    def build_prompt(self, campaign_name: str, content_data: dict) -> str:
        """
        Load and fill the prompt template for a given campaign.
        """
        campaign_dir = self.prompts_dir / campaign_name / "prompts"
        prompt_file = campaign_dir / "video_transcript_prompt.txt"

        if not prompt_file.exists():
            raise FileNotFoundError(f"Prompt file not found: {prompt_file}")

        template = prompt_file.read_text(encoding="utf-8")

        for key, value in content_data.items():
            template = template.replace(f"{{{{{key}}}}}", str(value))

        return template

    def build_script_package(self, campaign_name: str, content_data: dict) -> dict:
        prompt = self.build_prompt(campaign_name, content_data)
        return {
            "prompt": prompt
        }