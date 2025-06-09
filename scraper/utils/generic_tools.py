import os
import re
import time
import pandas as pd

from scraper.utils.stealth_tools import random_human_delay
from scraper.utils.browser_driver import launch_browser, shutdown_browser
from utils.path_manager import path_manager

async def close_popups(tab):
    await tab.sleep(random_human_delay(4, 6))  # Allow time for popup to appear

    print("🧹 Attempting to remove cross-origin popup iframe...")
    try:
        iframe = await tab.select("iframe#attentive_creative", timeout=10)
        if iframe:
            print("🔍 Found iframe — attempting to remove.")
            try:
                await iframe.apply("(el) => el.remove()")
                await tab.sleep(0.5)
                print("✅ Cross-origin iframe removed.")
            except Exception as e:
                if "Could not find node with given id" in str(e):
                    print("⚠️ Iframe disappeared before it could be removed.")
                else:
                    raise
        else:
            print("ℹ️ Iframe not found.")
    except Exception as e:
        if "Could not find node with given id" in str(e):
            print("⚠️ Iframe disappeared before removal (non-blocking).")
        else:
            print(f"❌ Failed to remove iframe: {type(e).__name__}: {e}")

async def login_to_advocare(username, password, proxy_config=None, headless=True):
    """Launch browser, navigate to login, and authenticate into AdvoCare."""
    browser = None
    try:
        browser = await launch_browser(proxy_config=proxy_config, headless=headless)
        tab = await browser.get("https://advocare.com/login")
        await close_popups(tab)

        email = await tab.select("#dwfrm_login_email")
        await email.focus()
        for i, c in enumerate(username):
            await email.send_keys(c)
            delay = random_human_delay(0.5, 0.8) if i % 5 == 4 else random_human_delay(0.3, 0.6)
            await tab.sleep(delay)

        await tab.sleep(random_human_delay(2, 4))

        pwd = await tab.select("#dwfrm_login_password")
        await pwd.focus()
        for i, c in enumerate(password):
            await pwd.send_keys(c)
            delay = random_human_delay(0.5, 0.8) if i % 5 == 4 else random_human_delay(0.3, 0.6)
            await tab.sleep(delay)

        await tab.sleep(random_human_delay(2, 4))

        login_btn = await tab.select("button[type='submit']")
        await login_btn.click()

        return browser, tab

    except Exception as e:
        print(f"❌ Login failed: {type(e).__name__}: {e}")
        if browser:
            await shutdown_browser(browser)
        return None, None

async def wait_for_ajax(tab, timeout=15):
    """Waits for Kendo Grid data to load on the current tab."""
    try:
        print("🔍 Waiting for #grid element...")
        await tab.wait_for("#grid", timeout=timeout)

        print("🔍 Monitoring Kendo grid data...")
        start = time.time()
        while time.time() - start < timeout:
            data_ready = await tab.evaluate("""
                (() => {
                    const grid = $("#grid").data("kendoGrid");
                    return grid && grid.dataSource && grid.dataSource.data().length > 0;
                })();
            """)
            if data_ready:
                print("✅ Grid data loaded.")
                return
            await tab.sleep(0.5)

        print("⚠️ Timed out waiting for grid data.")
    except Exception as e:
        print(f"❌ Error while waiting for AJAX grid data: {e}")

def flatten_kendo_record(record: dict) -> dict:
    def extract_value(val):
        if not isinstance(val, dict) or "type" not in val:
            return val
        if val["type"] == "object" and isinstance(val["value"], list):
            # Recursive flattening of nested object
            return {
                k: extract_value(v)
                for k, v in val["value"]
                if isinstance(v, dict)
            }
        return val.get("value", None)

    return {
        k: extract_value(v)
        for k, v in record.get("value", [])
    }

def get_latest_file(folder: str, prefix: str) -> str | None:
    """
    Finds the most recent file matching a `prefix_MM_YYYY.csv` pattern.
    """
    pattern = re.compile(rf"{re.escape(prefix)}_(\d{{2}})_(\d{{4}})\.csv")
    files = [f for f in os.listdir(folder) if re.match(pattern, f)]

    if not files:
        print(f"❌ No files found in {folder} matching prefix '{prefix}'.")
        return None

    files.sort(
        key=lambda x: (
            int(re.search(pattern, x).group(2)),  # Year
            int(re.search(pattern, x).group(1))   # Month
        ),
        reverse=True
    )

    latest_file = os.path.join(folder, files[0])
    print(f"✅ Using latest file: {latest_file}")
    return latest_file

def filter_unprocessed(values, column_name, output_path):
    """
    Generic deduplication utility to filter values not yet saved in a CSV column.
    """
    output_path = path_manager.get_path(output_path)
    if not output_path.exists():
        return values

    existing_df = pd.read_csv(output_path)
    if column_name not in existing_df.columns:
        return values

    existing = set(existing_df[column_name].astype(str).str.upper().str.strip())
    remaining = [v for v in values if str(v).upper().strip() not in existing]

    print(f"⚙️ Skipping {len(values) - len(remaining)} already-scraped {column_name.lower()}s.")
    print(f"🔄 {len(remaining)} {column_name.lower()}s remaining to scrape.")
    return remaining

def get_latest_customers(latest_file: str):
    df = pd.read_csv(latest_file)
    if 'fullName' not in df.columns:
        print("❌ 'fullName' column not found in the file.")
        return []

    customer_names = df['fullName'].dropna().apply(lambda x: " ".join(reversed(x.split(", "))).upper().strip())
    print(f"✅ Extracted {len(customer_names)} customer names.")
    return list(customer_names.unique())