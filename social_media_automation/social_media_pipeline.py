from pathlib import Path # TO-DO: use wills path_finder
import logging
from .clients.OpenAIClient import OpenAIClient
from .utils.ContentScriptBuilder import ContentScriptBuilder

class SocialMediaPipeline:
    def __init__(self, base_dir: Path = None, debug: bool = False):
        self.base_dir = base_dir or Path.cwd()
        self.debug = debug
        self.client = OpenAIClient(base_dir=self.base_dir, debug=debug)
        self.script_builder = ContentScriptBuilder(base_dir=self.base_dir, debug=debug)

        if debug:
            logging.basicConfig(level=logging.DEBUG)
            self.logger = logging.getLogger(__name__)
            self.logger.debug("SocialMediaPipeline initialized.")

    def run_script_generation(self, campaign_name: str, content_data: dict) -> str:
        prompt = self.script_builder.build_prompt(campaign_name, content_data)
        return self.client.generate_script(campaign_name, prompt)