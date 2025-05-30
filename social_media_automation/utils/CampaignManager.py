from pathlib import Path

def create_campaign_folders(base_dir: Path, campaign_name: str):
    """
    Create the folder structure and default templates for a new campaign.
    """
    campaign_dir = base_dir / "social_media_automation" / "campaigns" / campaign_name
    prompts_dir = campaign_dir / "prompts"
    templates_dir = campaign_dir / "script_templates"

    prompts_dir.mkdir(parents=True, exist_ok=True)
    templates_dir.mkdir(parents=True, exist_ok=True)

    # === Create default prompt template ===
    prompt_file = prompts_dir / "video_transcript_prompt.txt"
    if not prompt_file.exists():
        default_prompt = """
You are a social video content planner for AdvoCare Independent Distributors.

Your task is to generate a short-form creator script and supporting social media post content. Always comply with the following strict compliance guidelines:

---

⚠️ COMPLIANCE INSTRUCTIONS

- DO NOT use or imply any medical claims.
- DO NOT mention weight loss guarantees or numbers (e.g., "lose 10 lbs in 5 days").
- DO NOT use the following hashtags: #adhd, #add, #bloodpressure, #coronavirus, #fatburner, #weightloss
- DO NOT make any income or lifestyle claims (e.g., cars, vacations, "thanks to AdvoCare").
- DO NOT suggest results without proper disclaimers.
- Always include: “I’m an AdvoCare Independent Distributor.”
- Be compliant with FTC and supplement advertising regulations.

---

## Video Script
- Write a short video script (3–5 sentences).
- Introduce the product naturally.
- End with a friendly CTA to check the distributor link.
- Use the variables below where appropriate.

## Visual Scene
- Describe the setting, lighting, and tone of the video (e.g., casual kitchen, energetic gym, outdoor walk).

## Instagram Caption
- Short, catchy 1-line caption.
- 3–5 hashtags (no blacklisted tags, include #distributor).

## YouTube Metadata
- Title: Short and clickable.
- Description: 2–3 sentence summary ending with CTA and hashtags.

## Variables
- Product: {{product_name}}
- Persona: {{persona}}
- Benefit: {{product_benefit}}
""".strip()
        prompt_file.write_text(default_prompt, encoding="utf-8")

    return campaign_dir
