import os
import json
import argparse
import re
from pathlib import Path
from typing import Dict
from openai import OpenAI


class OpenAIClient:
    """
    Handles interactions with OpenAI's chat models using the updated SDK (v1+).
    Supports JSON-based prompt templates with system/user roles.
    """

    def __init__(self, prompt_path: Path, model: str = "gpt-4o-mini-2024-07-18"):
        self.api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not self.api_key:
            raise EnvironmentError("OPENAI_API_KEY is not set in environment variables.")

        self.client = OpenAI(api_key=self.api_key)
        self.prompt_path = prompt_path.resolve()
        self.model = model

    def load_prompt_json(self, filename: str) -> Dict[str, str]:
        path = self.prompt_path / filename
        if not path.exists():
            raise FileNotFoundError(f"Prompt file not found: {path}")
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def generate_personalization(self, prompt_json: Dict[str, str], lead_data: Dict[str, str]) -> str:
        """
        Replace placeholders in both system and user fields using lead and sender info.
        """
        # Normalize keys to snake_case
        def normalize_key(k: str) -> str:
            return k.lower().replace(" ", "_").replace("-", "_")

        context = {normalize_key(k): str(v).strip() for k, v in lead_data.items() if v}

        def replace_placeholders(template: str) -> str:
            for key, val in context.items():
                template = template.replace(f"{{{{{key}}}}}", val)
            return template

        system_prompt = replace_placeholders(prompt_json.get("system", ""))
        user_prompt = replace_placeholders(prompt_json.get("user", ""))

        # Log the user prompt for debugging
        #print("\n📨 Final USER prompt sent to OpenAI:\n" + "-" * 50)
        #print(user_prompt)
        #print("-" * 50 + "\n")

        # Detect any unreplaced placeholders
        unfilled = re.findall(r"{{(.*?)}}", user_prompt)
        if unfilled:
            print(f"⚠️  Warning: The following placeholders were not filled: {unfilled}")

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.6,
                max_tokens=100,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"❌ OpenAI error: {e}")
            return "Excited about your work!"



if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()

    parser = argparse.ArgumentParser(description="OpenAIClient Testing Utility")
    parser.add_argument("--simple-test", action="store_true", help="Run manual prompt input test")
    parser.add_argument("--prompt-test", action="store_true", help="Run template + lead test")
    parser.add_argument("--prompt-dir", type=str, default="campaigns/real_estate/prompt-templates", help="Path to prompt folder")
    parser.add_argument("--prompt-file", type=str, default="prompt_1.json", help="Prompt JSON file name")
    args = parser.parse_args()

    if args.simple_test:
        print("\n🧪 Manual prompt input:")
        try:
            client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
            prompt = input("Enter a custom prompt:\n> ")
            response = client.chat.completions.create(
                model="gpt-4o-mini-2024-07-18",
                messages=[
                    {"role": "system", "content": "You are a helpful assistant."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.5,
                max_tokens=100,
            )
            print("\n📌 Response:\n", response.choices[0].message.content.strip())
        except Exception as e:
            print(f"❌ Error during test prompt: {e}")

    elif args.prompt_test:
        print("\n🧪 Template personalization test:")
        prompt_dir = Path(args.prompt_dir)
        client = OpenAIClient(prompt_path=prompt_dir)

        prompt_json = client.load_prompt_json(args.prompt_file)
        sample_lead = {
            "first_name": "Rob",
            "company_name": "RobCo Realty",
            "job_title": "Director of Ops"
        }

        result = client.generate_personalization(prompt_json, sample_lead)
        print("\n📌 Personalization Output:\n", result)

    else:
        print("⚠️  Please specify --simple-test or --prompt-test to run.")
