import logging
import re

from datetime import datetime
from utils.result import Result
from social_media_automation.clients.OpenAIClient import OpenAIClient
from .global_utils import load_campaigns, save_campaigns
from .PromptManager import PromptManager

class CampaignManager:
    def __init__(self, debug: bool = False):
        self.debug = debug
        self.logger = logging.getLogger(__name__)
        if debug:
            logging.basicConfig(level=logging.DEBUG)
        self.campaigns = load_campaigns()
        self.prompt_manager = PromptManager()
        self.client = OpenAIClient(debug=debug)

        if self.debug:
            self.logger.debug("✅ CampaignManager initialized")

    # === Campaigns ===
    def get_campaigns(self) -> Result:
        return Result(success=True, data=self.campaigns)

    def get_campaign(self, key: str) -> dict | None:
        return next((c for c in self.campaigns if c["key"] == key), None)

    def create_campaign(self, key: str, name: str, description: str) -> Result:
        if any(c["key"] == key for c in self.campaigns):
            return Result(success=False, error=f"Campaign '{key}' already exists.")
        self.campaigns.append({
            "key": key,
            "name": name,
            "description": description,
            "variables": [
                { "name": "product", "type": "dropdown", "source": "products" }
            ],
            "scripts": [],
            "prompt_template": PromptManager.build_default_prompt()
        })
        save_campaigns(self.campaigns)
        return Result(success=True)

    def delete_campaign(self, key: str) -> Result:
        before = len(self.campaigns)
        self.campaigns = [c for c in self.campaigns if c["key"] != key]
        if len(self.campaigns) == before:
            return Result(success=False, error=f"Campaign '{key}' not found.")
        save_campaigns(self.campaigns)
        return Result(success=True)

    # === Variables ===
    def get_variables(self, key: str) -> Result:
        campaign = self.get_campaign(key)
        if not campaign:
            return Result(success=False, error=f"Campaign '{key}' not found.")
        vars_raw = campaign.get("variables", [])

        # Support legacy dict format
        if isinstance(vars_raw, dict):
            return Result(success=True, data=list(vars_raw.keys()))

        if isinstance(vars_raw, list):
            return Result(success=True, data=[v["name"] if isinstance(v, dict) else v for v in vars_raw])

        return Result(success=False, error="Invalid variable format.")

    def get_variable_schema(self, key: str) -> Result:
        campaign = self.get_campaign(key)
        if not campaign:
            return Result(success=False, error=f"Campaign '{key}' not found.")
        vars_raw = campaign.get("variables", [])
        return Result(success=True, data=vars_raw)

    def save_variables(self, key: str, updated_vars: list) -> Result:
        campaign = self.get_campaign(key)
        if not campaign:
            return Result(success=False, error=f"Campaign '{key}' not found.")
        campaign["variables"] = updated_vars
        save_campaigns(self.campaigns)
        return Result(success=True)

    def update_variable(self, key: str, var_name: str, var_type: str = "text", source: str = None) -> Result:
        campaign = self.get_campaign(key)
        if not campaign:
            return Result(success=False, error=f"Campaign '{key}' not found.")

        # Normalize
        new_var = { "name": var_name, "type": var_type }
        if source:
            new_var["source"] = source

        if isinstance(campaign.get("variables"), list):
            # Remove duplicates
            campaign["variables"] = [v for v in campaign["variables"] if v["name"] != var_name]
            campaign["variables"].append(new_var)
        else:
            # Upgrade legacy
            campaign["variables"] = [new_var]

        save_campaigns(self.campaigns)
        return Result(success=True)

    def delete_variable(self, key: str, var_name: str) -> Result:
        campaign = self.get_campaign(key)
        if not campaign:
            return Result(success=False, error=f"Campaign '{key}' not found.")

        if isinstance(campaign.get("variables"), list):
            before = len(campaign["variables"])
            campaign["variables"] = [v for v in campaign["variables"] if v["name"] != var_name]
            if len(campaign["variables"]) != before:
                save_campaigns(self.campaigns)
                return Result(success=True)
            return Result(success=False, error=f"Variable '{var_name}' not found.")
        else:
            return Result(success=False, error="Unsupported variable format.")

    @staticmethod
    def extract_variables(template_text: str) -> list[str]:
        return sorted(set(re.findall(r"\{\{(\w+)\}\}", template_text)))

    # === Execution ===
    def execute_campaign(self, key: str, content_data: dict, filename: str = None, save: bool = True) -> Result:
        campaign = self.get_campaign(key)
        if not campaign:
            return Result(success=False, error=f"Campaign '{key}' not found.")

        try:
            prompt = self.prompt_manager.build_prompt_from_template(campaign, content_data)
            script = self.client.generate_script(key, prompt)

            if save:
                if "scripts" not in campaign:
                    campaign["scripts"] = []

                timestamp = datetime.utcnow().isoformat()

                campaign["scripts"].append({
                    "id": filename,
                    "filename": filename,
                    "content": script,
                    "created_at": timestamp
                })
                save_campaigns(self.campaigns)
                return Result(success=True, data={"script": script, "saved_to": filename})

            return Result(success=True, data={"script": script, "saved_to": "Not saved (test mode)"})

        except Exception as e:
            self.logger.exception("❌ Failed to execute campaign.")
            return Result(success=False, error=f"❌ Execution failed: {str(e)}")
