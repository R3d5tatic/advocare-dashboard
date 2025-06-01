from datetime import datetime
from .CampaignManager import load_campaigns, save_campaigns

from utils.result import Result  # or wherever you put it

class ContentScriptManager:
    def __init__(self):
        self.campaigns = load_campaigns()

    def save_script(self, campaign_key: str, script_text: str, filename: str = None) -> Result:
        timestamp = datetime.utcnow().isoformat()
        filename = filename or f"script_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

        for campaign in self.campaigns:
            if campaign["key"] == campaign_key:
                campaign.setdefault("scripts", []).append({
                    "id": filename,
                    "filename": filename,
                    "content": script_text,
                    "created_at": timestamp
                })
                save_campaigns(self.campaigns)
                return Result(True, data={"filename": filename, "timestamp": timestamp})

        return Result(False, error=f"Campaign '{campaign_key}' not found.")

    def get_scripts(self, campaign_key: str) -> Result:
        for campaign in self.campaigns:
            if campaign["key"] == campaign_key:
                return Result(True, data=campaign.get("scripts", []))
        return Result(False, error=f"Campaign '{campaign_key}' not found.")

    def get_script(self, campaign_key: str, script_id: str) -> Result:
        for campaign in self.campaigns:
            if campaign["key"] == campaign_key:
                script = next((s for s in campaign.get("scripts", []) if s["id"] == script_id), None)
                if script:
                    return Result(True, data=script["content"])
                return Result(False, error=f"Script '{script_id}' not found in campaign '{campaign_key}'.")
        return Result(False, error=f"Campaign '{campaign_key}' not found.")

    def update_script(self, campaign_key: str, script_id: str, new_content: str) -> Result:
        for campaign in self.campaigns:
            if campaign["key"] == campaign_key:
                for script in campaign.get("scripts", []):
                    if script["id"] == script_id:
                        script["content"] = new_content
                        save_campaigns(self.campaigns)
                        return Result(True, data={"updated": True})
                return Result(False, error=f"Script '{script_id}' not found.")
        return Result(False, error=f"Campaign '{campaign_key}' not found.")

    def delete_script(self, campaign_key: str, script_id: str) -> Result:
        for campaign in self.campaigns:
            if campaign["key"] == campaign_key:
                scripts = campaign.get("scripts", [])
                new_scripts = [s for s in scripts if s["id"] != script_id]
                if len(scripts) != len(new_scripts):
                    campaign["scripts"] = new_scripts
                    save_campaigns(self.campaigns)
                    return Result(True, data={"deleted": True})
                return Result(False, error=f"Script '{script_id}' not found.")
        return Result(False, error=f"Campaign '{campaign_key}' not found.")