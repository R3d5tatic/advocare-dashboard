import os
from pathlib import Path
from typing import Dict


class EmailTemplate:
    """
    Fills cold email templates with personalized data from a campaign folder.
    """

    def __init__(self, campaign_name: str, base_dir: Path = None):
        """
        Args:
            campaign_name: Folder name of the campaign (e.g., 'real_estate')
            base_dir: Base path to project root (will look for campaigns directory inside)
        """
        if base_dir is None:
            base_dir = Path.cwd()

        # Ensure we're looking in the campaigns directory
        campaigns_dir = base_dir / "campaigns"
        if not campaigns_dir.exists():
            raise FileNotFoundError(f"Campaigns directory not found: {campaigns_dir}")

        self.campaign_path = campaigns_dir / campaign_name
        self.email_template_dir = self.campaign_path / "email-templates"
        self.prompt_template_dir = self.campaign_path / "prompt-templates"

        if not self.email_template_dir.exists():
            raise FileNotFoundError(f"Email template folder missing: {self.email_template_dir}")
        if not self.prompt_template_dir.exists():
            raise FileNotFoundError(f"Prompt template folder missing: {self.prompt_template_dir}")

    def load_template(self, template_name: str, template_type: str = "email") -> str:
        """
        Loads a template file from either email or prompt folder.
        """
        folder = self.email_template_dir if template_type == "email" else self.prompt_template_dir
        path = folder / template_name
        if not path.exists():
            raise FileNotFoundError(f"Template not found: {path}")
        return path.read_text(encoding="utf-8")

    def fill_template(self, template_text: str, data: Dict[str, str]) -> str:
        """
        Replaces placeholders like {{first_name}} in the template with actual values.
        Ensures all values are properly converted to strings and handles None values.
        """
        for key, value in data.items():
            # Convert None to empty string and ensure string type
            safe_value = str(value) if value is not None else ""
            template_text = template_text.replace(f"{{{{{key}}}}}", safe_value)
        return template_text

    def generate_email(self, template_name: str, data: Dict[str, str], template_type: str = "email") -> str:
        """
        Loads and fills a template with the provided data.
        """
        template = self.load_template(template_name, template_type)
        return self.fill_template(template, data)


if __name__ == "__main__":
    # Example usage
    campaign_name = "real_estate"
    generator = EmailTemplate(campaign_name=campaign_name)

    sample_data = {
        "first_name": "Rob",
        "company_name": "RobCo Realty",
        "job_title": "Director of Ops",
        "personalization_line": "Saw your team just opened a new office in Charlotte — looks like exciting growth!",
        "your_name": "Leonardo",
        "your_contact_info": "leonardo@example.com"
    }

    try:
        filled_email = generator.generate_email("intro_email_1.txt", sample_data)
        print("📧 Final Email:\n")
        print(filled_email)
    except FileNotFoundError as e:
        print(f"❌ Error: {e}")
