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

def build_prompt_from_template(campaign: dict, content_data: dict) -> str:
    """
    Builds a prompt from the campaign's stored prompt_template and its variables.
    Content_data takes precedence over stored variables.
    """
    template = campaign.get("prompt_template", "")
    stored_vars = campaign.get("variables", {})
    merged = {**stored_vars, **content_data}

    # Handle special case for product_benefits
    if "product_benefits" in merged and isinstance(merged["product_benefits"], list):
        merged["product_benefits_list"] = "\n".join(f"- {b}" for b in merged["product_benefits"])

    for key, value in merged.items():
        if isinstance(value, list):
            continue  # ignore unflattened lists
        template = template.replace(f"{{{{{key}}}}}", str(value))

    return template

def build_full_prompt(
    compliance: str,
    script: str,
    visual: str,
    instagram: str,
    youtube: str,
    variables: dict
) -> str:
    def section(header: str, body: str) -> str:
        return f"## {header}\n{body.strip()}"

    variable_block = "\n".join([f"- {k}: {v}" for k, v in variables.items()])

    full_prompt = (
        "You are a social video content planner for AdvoCare Independent Distributors.\n\n"
        "Your task is to generate a short-form creator script and supporting social media post content. Always comply with the following strict compliance guidelines:\n\n"
        "---\n\n"
        f"{compliance.strip()}\n\n"
        "---\n\n"
        f"{section('Video Script', script)}\n\n"
        f"{section('Visual Scene', visual)}\n\n"
        f"{section('Instagram Caption', instagram)}\n\n"
        f"{section('YouTube Metadata', youtube)}\n\n"
        f"{section('Variables', variable_block)}"
    )
    return full_prompt.strip()

def get_prompt(campaigns: list[dict], campaign_key: str) -> dict:
    for campaign in campaigns:
        if campaign["key"] == campaign_key:
            return {"success": True, "prompt": campaign.get("prompt_template", "")}
    return {"success": False, "error": f"Campaign '{campaign_key}' not found."}

def save_prompt(campaigns: list[dict], campaign_key: str, prompt: str) -> dict:
    for campaign in campaigns:
        if campaign["key"] == campaign_key:
            campaign["prompt_template"] = prompt
            save_campaigns(campaigns)
            return {"success": True}
    return {"success": False, "error": f"Campaign '{campaign_key}' not found."}

def parse_prompt_sections(prompt: str) -> tuple:
    """
    Parses the structured prompt into sections:
    Compliance, Script, Visual, Instagram, YouTube, Variables.
    Returns a tuple of strings.
    """
    try:
        parts = prompt.split('---')
        compliance_block = parts[1].strip() if len(parts) > 1 else ""

        content_block = parts[2] if len(parts) > 2 else ""
        sections = content_block.split("##")

        script_block = sections[1].strip() if len(sections) > 1 else ""
        visual_block = sections[2].strip() if len(sections) > 2 else ""
        instagram_block = sections[3].strip() if len(sections) > 3 else ""
        youtube_block = sections[4].strip() if len(sections) > 4 else ""
        variable_block = sections[5].strip() if len(sections) > 5 else ""

        return compliance_block, script_block, visual_block, instagram_block, youtube_block, variable_block

    except Exception:
        return "", "", "", "", "", ""

def extract_variables(template_text: str) -> list[str]:
    import re
    return sorted(set(re.findall(r"\{\{(\w+)\}\}", template_text)))