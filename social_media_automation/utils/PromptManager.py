import re

from .global_utils import save_campaigns, load_campaigns
from utils.result import Result

class PromptManager:
    def __init__(self):
        self.campaigns = load_campaigns()

    # === Static Default Sections ===
    @staticmethod
    def default_system_section() -> str:
        return """## SYSTEM INSTRUCTIONS
You are a social video content planner for AdvoCare Independent Distributors.
Your task is to generate a short-form creator script and supporting social media post content. Always comply with the following strict compliance guidelines."""

    @staticmethod
    def default_compliance_section() -> str:
        return """## COMPLIANCE GUIDELINES
- DO NOT use or imply any medical claims.
- DO NOT mention weight loss guarantees or numbers.
- DO NOT use the following hashtags: #adhd, #add, #weightloss
- DO NOT make income or lifestyle claims.
- Always include: “I’m an AdvoCare Independent Distributor.”"""

    @staticmethod
    def default_video_script_section() -> str:
        return """## VIDEO SCRIPT
- Introduce the product naturally.
- Write a 3–5 sentence script.
- End with a friendly CTA to check the distributor link."""

    @staticmethod
    def default_environment_section() -> str:
        return """## ENVIRONMENT
- Describe the scene, energy, and lighting."""

    @staticmethod
    def default_instagram_section() -> str:
        return """## INSTAGRAM CAPTION
- Short catchy caption.
- 3–5 compliant hashtags including #distributor."""

    @staticmethod
    def default_youtube_section() -> str:
        return """## YOUTUBE METADATA
- Title: Short and clickable.
- Description: 2–3 lines ending in CTA + hashtags."""

    @staticmethod
    def default_variables_section() -> str:
        return """## VARIABLES"""

    @classmethod
    def build_default_prompt(cls) -> str:
        return (
            f"{cls.default_system_section()}\n\n"
            f"{cls.default_compliance_section()}\n\n"
            f"{cls.default_video_script_section()}\n\n"
            f"{cls.default_environment_section()}\n\n"
            f"{cls.default_instagram_section()}\n\n"
            f"{cls.default_youtube_section()}\n\n"
            f"{cls.default_variables_section()}"
        ).strip()

    # === Prompt Logic ===
    def build_prompt_from_template(self, campaign: dict, content_data: dict) -> str:
        template = campaign.get("prompt_template", "")
        if "prompt_sections" in campaign:
            sections = campaign["prompt_sections"]
            template = self.build_full_prompt(
                sections.get("system", ""),
                sections.get("compliance", ""),
                sections.get("script", ""),
                sections.get("environment", ""),
                sections.get("instagram", ""),
                sections.get("youtube", ""),
                {v['name']: v.get('type', 'text') for v in campaign.get("variables", [])}
            )
            
        variables = campaign.get("variables", [])

        # Normalize variable schema
        if isinstance(variables, dict):
            variables = [{"name": k} for k in variables.keys()]
        elif isinstance(variables, list) and all(isinstance(v, str) for v in variables):
            variables = [{"name": v} for v in variables]

        merged = {}

        for var in variables:
            key = var["name"]
            val = content_data.get(key, f"{{{{{key}}}}}")  # fallback to {{key}} literal
            merged[key] = val

        # ✨ Handle product_name → product aliasing
        if "product_name" in content_data:
            merged.setdefault("product", content_data["product_name"])

        # ✨ Handle product_benefits list → bullet block
        benefits = content_data.get("product_benefits", [])
        if isinstance(benefits, list):
            merged["product_benefits_list"] = "\n".join(f"- {b}" for b in benefits)

        # 🔁 Replace all {{var}} instances
        for key, value in merged.items():
            if isinstance(value, list):
                continue
            template = template.replace(f"{{{{{key}}}}}", str(value))

        return template

    @staticmethod
    def build_full_prompt(system_instructions, compliance, script, environment, instagram, youtube, variables: dict) -> str:
        def section(header: str, body: str) -> str:
            return f"## {header}\n{body.strip()}"

        variable_block = "\n".join([f"- {k}: {v}" for k, v in variables.items()])
        return (
            f"{section('System Instructions', system_instructions)}\n\n"
            f"{section('Compliance Guidelines', compliance)}\n\n"
            f"{section('Video Script', script)}\n\n"
            f"{section('Environment', environment)}\n\n"
            f"{section('Instagram Caption', instagram)}\n\n"
            f"{section('YouTube Metadata', youtube)}\n\n"
            f"{section('Variables', variable_block)}"
        ).strip()

    @staticmethod
    def parse_prompt_sections(prompt: str) -> tuple:
        try:
            sections = [s for s in prompt.split("##") if s.strip()]

            def clean(section: str) -> str:
                lines = section.strip().splitlines()
                known = ["system instructions", "compliance guidelines", "video script", "environment", "instagram caption", "youtube metadata", "variables"]
                if lines and lines[0].strip().lower() in known:
                    return "\n".join(lines[1:]).strip()
                return section.strip()

            system      = clean(sections[0]) if len(sections) > 0 else ""
            compliance  = clean(sections[1]) if len(sections) > 1 else ""
            script      = clean(sections[2]) if len(sections) > 2 else ""
            environment = clean(sections[3]) if len(sections) > 3 else ""
            insta       = clean(sections[4]) if len(sections) > 4 else ""
            youtube     = clean(sections[5]) if len(sections) > 5 else ""
            variables   = clean(sections[6]) if len(sections) > 6 else ""

            return system, compliance, script, environment, insta, youtube, variables

        except Exception:
            return "", "", "", "", "", "", ""

    # === Accessors ===
    def get_prompt(self, key: str) -> Result:
        for c in self.campaigns:
            if c["key"] == key:
                if "prompt_sections" in c:
                    sections = c["prompt_sections"]
                    full = self.build_full_prompt(
                        sections.get("system", ""),
                        sections.get("compliance", ""),
                        sections.get("script", ""),
                        sections.get("environment", ""),
                        sections.get("instagram", ""),
                        sections.get("youtube", ""),
                        {v['name']: v.get('type', 'text') for v in c.get("variables", [])}
                    )
                    return Result(success=True, data=full)
                elif "prompt_template" in c:
                    return Result(success=True, data=c["prompt_template"])
        return Result(success=False, error=f"Campaign '{key}' not found.")

    def save_prompt_sections(self, key: str, system, compliance, script, environment, instagram, youtube) -> Result:
        for c in self.campaigns:
            if c["key"] == key:
                c["prompt_sections"] = {
                    "system": system,
                    "compliance": compliance,
                    "script": script,
                    "environment": environment,
                    "instagram": instagram,
                    "youtube": youtube
                }

                variables = c.get("variables", [])
                var_dict = {v["name"]: v.get("type", "text") for v in variables}
                c["prompt_template"] = self.build_full_prompt(
                    system, compliance, script, environment, instagram, youtube, var_dict
                )

                save_campaigns(self.campaigns)
                return Result(success=True)

        return Result(success=False, error=f"Campaign '{key}' not found.")

    def save_prompt(self, key: str, prompt: str) -> Result:
        system, compliance, script, environment, instagram, youtube, _ = self.parse_prompt_sections(prompt)
        return self.save_prompt_sections(key, system, compliance, script, environment, instagram, youtube)
