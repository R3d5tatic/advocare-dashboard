#!/usr/bin/env python3
import os
import re
import sys
import argparse
import json
from pathlib import Path
from urllib.parse import urlparse
from typing import Dict, Optional

# Add the project root to Python path -- this is so it doesnt bug about not finding utils
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.append(str(project_root))

from utils.clients.ExperteClient import ExperteClient
from utils.clients.HunterClient import HunterClient
from utils.clients.GoogleSheetClient import GoogleSheetClient
from utils.scraping_tools.stealth import setup_driver, human_delay
from tqdm import tqdm

# ─── ENV CONFIG ───────────────────────────────────────── #
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID")
EXPERTE_API_KEY = os.getenv("EXPERTE_API_KEY")


# ─── Error Logging ────────────────────────────────────────────────────────── #
ERROR_LOG_PATH = Path("logs/email_generation_pipeline_errors.log")

def log_error(message: str):
    ERROR_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with ERROR_LOG_PATH.open("a") as f:
        f.write(message + "\n")

# ─── Cleaning Utilities ──────────────────────────────────────────────────── #
def extract_clean_company_name(raw_org: str) -> str | None:
    if not raw_org:
        return None
    cleaned = re.sub(r"\[.*?\]", "", raw_org)
    cleaned = cleaned.lower().strip()
    cleaned = re.sub(r"[^a-z0-9.\-]", "", cleaned)
    if cleaned in ("self-employed", "freelancer", "consultant", ""):
        return None
    return cleaned


def extract_clean_name(raw_name: str) -> str | None:
    if not raw_name:
        return None
    cleaned = re.sub(r",?\s*(MBA|PhD|Esq\.?|Jr\.?|Sr\.? )$", "", raw_name, flags=re.IGNORECASE)
    return " ".join(cleaned.strip().split())

# ─── Core Pipeline ───────────────────────────────────────────────────────── #
class EmailGeneration:
    def __init__(self, provider="experte", filters=None, use_hunter_backup=False):
        """
        Initialize email generation pipeline.
        
        Args:
            provider: Email finding service to use ('experte' or 'hunter')
            filters: Dictionary of filters to apply to leads
            use_hunter_backup: Whether to use Hunter.io as backup when primary provider fails
        """
        self.provider = provider
        self.filters = filters or {}
        self.use_hunter_backup = use_hunter_backup
        
        # Initialize Google Sheets client
        self.sheet = GoogleSheetClient(spreadsheet_id=SPREADSHEET_ID, worksheet="Leads Tracker")
        self.sheet.connect()
        
        # Initialize email finder clients
        if provider == "experte":
            self.client = ExperteClient(api_token=EXPERTE_API_KEY)
        elif provider == "hunter" or use_hunter_backup:
            self.hunter_client = HunterClient()
        
        # Initialize other necessary clients...
        
    def find_email(self, lead: Dict) -> Optional[Dict]:
        """Find email using selected provider with optional Hunter.io backup."""
        result = None
        notes = []
        name = f"{lead.get('First Name', '').strip()} {lead.get('Last Name', '').strip()}".strip()
        domain = lead.get("Company Domain", "").strip()

        # Try Experte first
        if self.provider == "experte":
            try:
                result = self._find_email_experte(lead)
                if result:
                    notes.append("Found via Experte")
                else:
                    print(f"❌ Experte found no valid email for {name} @ {domain}")
            except Exception as e:
                notes.append(f"Experte error: {str(e)}")

        # Try Hunter directly
        elif self.provider == "hunter":
            try:
                result = self._find_email_hunter(lead)
                if result:
                    notes.append("Found via Hunter.io")
                else:
                    print(f"❌ Hunter.io found no valid email for {name} @ {domain}")
            except Exception as e:
                notes.append(f"Hunter.io error: {str(e)}")

        # Try Hunter as backup if Experte failed
        if not result and self.use_hunter_backup and self.provider != "hunter":
            print("🔄 Trying Hunter.io as backup...")
            try:
                result = self._find_email_hunter(lead)
                if result:
                    notes.append("Found via Hunter.io backup")
                else:
                    print(f"❌ Hunter.io backup found no valid email for {name} @ {domain}")
            except Exception as e:
                notes.append(f"Hunter.io backup error: {str(e)}")

        if result:
            result["notes"] = " | ".join(notes)
        return result


    
    def _find_email_hunter(self, lead: Dict) -> Optional[Dict]:
        """Find and verify email using Hunter.io."""
        first_name = lead.get("First Name", "").strip()
        last_name = lead.get("Last Name", "").strip()
        company_domain = lead.get("Company Domain", "").strip()
        
        if not all([first_name, last_name, company_domain]):
            return None
            
        result = self.hunter_client.find_email_with_verification(
            domain=company_domain,
            first_name=first_name,
            last_name=last_name
        )
        
        if not result:
            return None
            
        return {
            "email": result["email"],
            "confidence": result["score"],
            "status": result["verification"].get("status", "unknown")
        }
    
    def _find_email_experte(self, lead: Dict) -> Optional[Dict]:
        """Find email using Experte (existing implementation)"""
        # Your existing Experte implementation here
        pass

    def run(self, delay_every: int = 10, delay_sec: int = 5, headless: bool = True) -> None:
        """
        1) Read rows with empty email addresses
        2) Apply additional filters
        3) For each row:
            a) generate candidates
            b) verify via Selenium
            c) queue update
        4) Batch-update Email Address and Notes columns
        """
        # Read only rows where Email Address is empty
        # Now returns [(row_num, row_data), ...]
        rows_with_indices = self.sheet.read_rows_with_filter(
            column_range="A:O",
            empty_columns=["Email Address"]
        )

        updates = []
        for original_row_num, row in tqdm(rows_with_indices, desc="🔍 Processing Leads"):
            # Apply additional filters if any
            skip = False
            for col, val in self.filters.items():
                if row.get(col) != val:
                    skip = True
                    break
            if skip:
                continue

            # build name
            first = row.get("First Name") or row.get("first_name") or ""
            last = row.get("Last Name") or row.get("last_name") or ""
            name_raw = f"{first} {last}".strip()
            name = extract_clean_name(name_raw)
            if not name:
                self.sheet.write_rows(
                    {"Notes": f"Could not process name for {first} {last}"},
                    row_indices=[original_row_num - 2],  # Convert to 0-based index
                    mode="append"
                )
                continue

            # determine domain
            website = row.get("Company Website") or row.get("company_website")
            if website:
                parsed = urlparse(website)
                domain_raw = parsed.netloc or parsed.path
            else:
                domain_raw = row.get("Company Name") or row.get("company_name") or ""
            domain = extract_clean_company_name(domain_raw)
            if not domain:
                self.sheet.write_rows(
                    {"Notes": f"Could not determine domain for {first} {last}"},
                    row_indices=[original_row_num - 2],  # Convert to 0-based index
                    mode="append"
                )
                continue

            # Try to find email using the find_email method which includes Hunter.io backup
            try:
                result = self.find_email(row)
                if result and result.get("email"):
                    self.sheet.write_rows(
                        {
                            "Email Address": result["email"],
                            "Notes": result.get("notes", "")
                        },
                        row_indices=[original_row_num - 2],  # Convert to 0-based index
                        mode="overwrite"
                    )
                    updates.append(original_row_num)
                else:
                    self.sheet.write_rows(
                        {"Notes": f"No valid email found for {first} {last}"},
                        row_indices=[original_row_num - 2],  # Convert to 0-based index
                        mode="append"
                    )
            except Exception as e:
                error_msg = f"Error finding email for {first} {last}: {str(e)}"
                log_error(f"[generate] {name}@{domain} — {e}")
                self.sheet.write_rows(
                    {"Notes": error_msg},
                    row_indices=[original_row_num - 2],  # Convert to 0-based index
                    mode="append"
                )
                continue

            # throttle
            if len(updates) % delay_every == 0:
                human_delay(1, delay_sec)

        if updates:
            print(f"✅ Updated {len(updates)} rows with valid emails")

# ─── CLI Entrypoint ───────────────────────────────────────────────────────── #
def main():
    parser = argparse.ArgumentParser(
        description="Auto-generate and verify blank Email Addresses via Experte or Hunter."
    )
    parser.add_argument(
        "--provider", choices=("experte", "hunter"), default="experte",
        help="Email-finder to use (default: experte)."
    )
    parser.add_argument(
        "--token",
        help="Optional: API token/key for Experte or Hunter. Will use EXPERTE_API_KEY from env if not provided."
    )
    parser.add_argument(
        "--sheet-id",
        help="Optional: Google Sheet ID. Will use SPREADSHEET_ID from env if not provided."
    )
    parser.add_argument(
        "--filters", type=str, default=None,
        help="JSON string or path to JSON file of column filters."
    )
    parser.add_argument(
        "--delay-every", type=int, default=10,
        help="Rows to process before a human delay."
    )
    parser.add_argument(
        "--delay-sec", type=int, default=5,
        help="Seconds to sleep during throttling."
    )
    parser.add_argument(
        "--headless", action="store_true",
        help="Run browser headlessly during verification."
    )
    parser.add_argument(
        "--email-only", action="store_true",
        help="Flag to indicate this is being run in email-only mode"
    )
    args = parser.parse_args()

    # Use env vars if args not provided
    token = args.token or EXPERTE_API_KEY
    sheet_id = args.sheet_id or SPREADSHEET_ID

    if not token:
        raise ValueError("No API token provided. Set EXPERTE_API_KEY in env or pass --token")
    if not sheet_id:
        raise ValueError("No sheet ID provided. Set SPREADSHEET_ID in env or pass --sheet-id")

    # parse filters
    filters = {}
    if args.filters:
        try:
            # if file path provided
            path = Path(args.filters)
            if path.exists():
                filters = json.loads(path.read_text(encoding='utf-8'))
            else:
                filters = json.loads(args.filters)
        except Exception as e:
            print(f"⚠️ Could not parse filters: {e}")

    pipeline = EmailGeneration(
        provider=args.provider,
        filters=filters,
    )
    pipeline.run(
        delay_every=args.delay_every,
        delay_sec=args.delay_sec,
        headless=args.headless,
    )

if __name__ == "__main__":
    main()
