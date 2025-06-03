import json
from utils.path_manager import path_manager

CAMPAIGN_FILE = path_manager.get_social_media_path("config", "campaigns.json")

def load_campaigns() -> list:
    if CAMPAIGN_FILE.exists():
        with open(CAMPAIGN_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_campaigns(data: list):
    with open(CAMPAIGN_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)