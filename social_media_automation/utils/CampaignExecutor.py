from pathlib import Path # TO-DO: Change to wills path finder
from ..utils.ContentScriptBuilder import ContentScriptBuilder
from ..clients.OpenAIClient import OpenAIClient
from ..utils.ScriptSaver import ScriptSaver
import logging

class CampaignExecutor:
    def __init__(self, base_dir: Path = None, debug: bool = False):
        self.base_dir = base_dir or Path.cwd()
        self.debug = debug
        self.builder = ContentScriptBuilder(base_dir=self.base_dir, debug=debug)
        self.client = OpenAIClient(base_dir=self.base_dir, debug=debug)
        self.saver = ScriptSaver(base_dir=self.base_dir)

        if debug:
            logging.basicConfig(level=logging.DEBUG)
            self.logger = logging.getLogger(__name__)
            self.logger.debug("CampaignExecutor initialized.")

    def execute_campaign(self, campaign_name: str, content_data: dict, filename: str = None, save: bool = True) -> dict:
        try:
            package = self.builder.build_script_package(campaign_name, content_data)
            script = self.client.generate_script(campaign_name, package["prompt"])

            if save:
                path = self.saver.save_script(
                    campaign_name,
                    script,
                    filename_override=filename
                )
            else:
                path = None

            return {
                "success": True,
                "saved_to": str(path) if path else "Not saved (test mode)",
                "script": script,
            }

        except Exception as e:
            return {
                "success": False,
                "error": f"❌ Campaign failed: {str(e)}"
            }
