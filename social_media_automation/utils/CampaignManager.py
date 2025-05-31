import json
import logging
from social_media_automation.clients.OpenAIClient import OpenAIClient
from .campaign_utils import build_prompt_from_template, save_campaigns, load_campaigns
from utils.result import Result

class CampaignManager:
    def __init__(self, debug: bool = False):
        self.debug = debug
        self.logger = logging.getLogger(__name__)
        if debug:
            logging.basicConfig(level=logging.DEBUG)
        self.logger.debug("✅ CampaignManager initialized")
        self.campaigns = load_campaigns()
        self.client = OpenAIClient(debug=debug)

    def get_campaigns(self) -> Result:
        return Result(True, data=self.campaigns)

    def get_campaign(self, key: str) -> Result:
        campaign = next((c for c in self.campaigns if c["key"] == key), None)
        if campaign:
            return Result(True, data=campaign)
        return Result(False, error=f"Campaign '{key}' not found.")

    def create_campaign(self, key: str, name: str, description: str) -> dict:
        if any(c["key"] == key for c in self.campaigns):
            return Result(success=False, error=f"Campaign '{key}' already exists.")

        default_prompt = """
    You are a social video content planner for AdvoCare Independent Distributors.

    Your task is to generate a short-form creator script and supporting social media post content. Always comply with the following strict compliance guidelines:

    ---

    ## Compliance Instructions
    - DO NOT use or imply any medical claims.
    - DO NOT mention weight loss guarantees or numbers.
    - DO NOT use the following hashtags: #adhd, #add, #weightloss
    - DO NOT make income or lifestyle claims.
    - Always include: “I’m an AdvoCare Independent Distributor.”

    ---

    ## Video Script
    - Introduce the product naturally.
    - Write a 3–5 sentence script.
    - End with a friendly CTA to check the distributor link.

    ## Visual Scene
    - Describe the scene, energy, and lighting.

    ## Instagram Caption
    - Short catchy caption.
    - 3–5 compliant hashtags including #distributor.

    ## YouTube Metadata
    - Title: Short and clickable.
    - Description: 2–3 lines ending in CTA + hashtags.

    ## Variables
    - product_name: {{product_name}}
    - persona: {{persona}}
    - product_benefits: {{product_benefits}}
    """.strip()

        default_variables = {
            "product_name": "Spark®",
            "persona": "busy professionals",
            "product_benefits": "Energy boost, mental focus, metabolism support"
        }

        new_campaign = {
            "key": key,
            "name": name,
            "description": description,
            "variables": default_variables,
            "scripts": [],
            "prompt_template": default_prompt
        }

        self.campaigns.append(new_campaign)
        save_campaigns(self.campaigns)
        return {"success": True, "campaign": new_campaign}

    def delete_campaign(self, key: str) -> dict:
        initial_count = len(self.campaigns)
        self.campaigns = [c for c in self.campaigns if c["key"] != key]
        save_campaigns(self.campaigns)
        if len(self.campaigns) < initial_count:
            return {"success": True}
        return {"success": False, "error": f"Campaign '{key}' not found."}

    # === Variable Management ===
    def get_variables(self, key: str) -> Result:
        result = self.get_campaign(key)
        if result.success:
            return Result(True, data=result.data.get("variables", {}))
        return result

    def update_variable(self, key: str, var_name: str, value: str) -> Result:
        result = self.get_campaign(key)
        if result.success:
            result.data.setdefault("variables", {})[var_name] = value
            save_campaigns(self.campaigns)
            return Result(True, data={"updated": True})
        return result

    def delete_variable(self, key: str, var_name: str) -> Result:
        result = self.get_campaign(key)
        if result.success:
            variables = result.data.get("variables", {})
            if var_name in variables:
                del variables[var_name]
                save_campaigns(self.campaigns)
                return Result(True, data={"deleted": True})
            return Result(False, error=f"Variable '{var_name}' not found.")
        return result

    def save_variables(self, key: str, variables: dict) -> Result:
        campaign = self.get_campaign(key)
        if not campaign:
            return Result(False, error=f"Campaign '{key}' not found.")
        campaign["variables"] = variables
        save_campaigns(self.campaigns)
        return Result(success=True, data=variables)
    
    def execute_campaign(self, key: str, content_data: dict, filename: str = None, save: bool = True) -> Result:
        try:
            result = self.get_campaign(key)
            if not result.success:
                return result

            campaign = result.data
            prompt = build_prompt_from_template(campaign, content_data)
            script = self.client.generate_script(key, prompt)

            if save:
                add_result = self.add_script(key, script, filename)
                if not add_result.success:
                    return add_result
                return Result(True, data={"script": script, "saved_to": add_result.data["filename"]})

            return Result(True, data={"script": script, "saved_to": "Not saved (test mode)"})

        except Exception as e:
            self.logger.exception("❌ Campaign execution failed")
            return Result(False, error=f"❌ Campaign execution failed: {str(e)}")

    # === Script Saving ===
    def add_script(self, key: str, script_text: str, filename: str = None) -> Result:
        from datetime import datetime
        timestamp = datetime.utcnow().isoformat()
        filename = filename or f"script_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

        result = self.get_campaign(key)
        if result.success:
            campaign = result.data
            campaign.setdefault("scripts", []).append({
                "id": filename,
                "filename": filename,
                "content": script_text,
                "created_at": timestamp
            })
            save_campaigns(self.campaigns)
            return Result(True, data={"filename": filename, "timestamp": timestamp})

        return result