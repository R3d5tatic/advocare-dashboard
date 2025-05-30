import json
from pathlib import Path # TO-DO: Change to wills path finder
from datetime import datetime

class ScriptSaver:
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir

    def save_script(self, campaign: str, script_text: str, filename_override: str = None) -> Path:
        script_dir = self.base_dir / "social_media_automation" / "campaigns" / campaign / "script_templates"
        script_dir.mkdir(parents=True, exist_ok=True)

        filename = f"{filename_override}.txt" if filename_override else f"script_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        path = script_dir / filename

        path.write_text(script_text, encoding="utf-8")
        return path