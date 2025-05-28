import os
import time
import pandas as pd

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from .generic_tools import close_popups, wait_for_ajax
from .stealth_tools import random_human_delay

# ───────────── Shared Section Metadata ─────────────
REPORTS = {
    "customers": {
        "link": "/en-us/MyCustomer",
    },
    "new_customers": {
        "link": "/en-us/NewCustomers",
    },
    "pcs_tracker": {
        "link": "/en-us/TeamPCQualTracker",
    }
}

def navigate_to_reports(driver):
    random_human_delay()
    close_popups(driver)

    btn = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((
            By.CSS_SELECTOR,
            "button[aria-controls='account-details-7'], button[aria-controls='accounts-detail-btn-7']"
        ))
    )
    btn.click()
    print("✅ Reports accordion expanded.")

    panel_id = (
        "account-details-7"
        if driver.find_elements(By.ID, "account-details-7")
        else "accounts-detail-btn-7"
    )
    link = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((
            By.CSS_SELECTOR,
            f"div#{panel_id} a.b-account_subnav-link[target='_blank']"
        ))
    )
    driver.execute_script("arguments[0].click();", link)
    print("✅ Clicked 'All Reports' (new tab opened).")


def switch_to_reports_tab(driver):
    close_popups(driver)

    original_handle = driver.current_window_handle
    WebDriverWait(driver, 10).until(EC.number_of_windows_to_be(2))
    for handle in driver.window_handles:
        if handle != original_handle:
            driver.switch_to.window(handle)
            print("🔄 Switched to the All Reports tab.")
            break


def navigate_to_section(driver, section):
    random_human_delay()
    close_popups(driver)

    href = REPORTS[section].get("link")

    btn = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, f"a.ReportButton[href='{href}']"))
    )
    btn.click()
    print(f"✅ Navigated to {href}")


def get_months(driver):
    sel = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.CSS_SELECTOR, "select#selectMonth"))
    )
    return [opt.get_attribute("value")
            for opt in sel.find_elements(By.TAG_NAME, "option")
            if opt.get_attribute("value")], sel


def extract_month_map(driver):
    month_map = {}
    month_options = driver.execute_script("""
        return Array.from(document.querySelectorAll("#selectMonth option")).map(opt => ({
            id: opt.value,
            text: opt.textContent.trim()
        }));
    """)
    for month in month_options:
        month_map[month["id"]] = month["text"].replace("/", "_")
    print(f"📅 Extracted Month Map: {month_map}")
    return month_map


def scrape_section(driver, section, debug):
    random_human_delay()
    close_popups(driver)

    if section not in REPORTS:
        print(f"Unsupported section: {section}")
        return

    section_dir = os.path.join("data/metrics", section)
    os.makedirs(section_dir, exist_ok=True)

    if section == "pcs_tracker":
        try:
            print("🔍 Waiting for PCS Tracker grid to load...")
            wait_for_ajax(driver)

            records = driver.execute_script("""
                var grid = $("#grid").data("kendoGrid");
                if (!grid) return [];
                return grid.dataSource.view().map(item => item.toJSON());
            """)
            print(f"↳ Retrieved {len(records)} rows from PCS Tracker")

            if not records:
                print("⚠️ No records found.")
                return

            df = pd.json_normalize(records)
            csv_path = os.path.join(section_dir, "advocare_pcs_discount_tracker.csv")
            df.to_csv(csv_path, index=False)
            print(f"✅ Saved PCS Tracker to {csv_path}")
        except Exception as e:
            print(f"❌ PCS Tracker error: {e}")
        return

    # Default section scraping (with month dropdown)
    try:
        months, sel = get_months(driver)
        month_map = extract_month_map(driver)
        latest_month = months[0]
        month_date_str = month_map.get(str(latest_month), "Unknown_Month")

        print(f"🕒 Selecting latest month {latest_month}…")
        driver.execute_script(
            "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('change'));",
            sel, latest_month
        )
        wait_for_ajax(driver)

        print("🔍 Extracting grid records…")
        records = driver.execute_script("""
            var grid = $("#grid").data("kendoGrid");
            if (!grid) return [];
            return grid.dataSource.view().map(function(item) {
                var raw = item.toJSON();
                raw.lastOrderDate = item.lastOrderDate instanceof Date
                    ? item.lastOrderDate.toISOString()
                    : (typeof item.lastOrderDate === 'string' ? item.lastOrderDate : null);
                return raw;
            });
        """)

        print(f"↳ Retrieved {len(records)} rows for {month_date_str}")
        if not records:
            print("⚠️ No data in grid.")
            return

        df = pd.json_normalize(records)
        if "lastOrderDate" in df.columns:
            df["lastOrderDate"] = pd.to_datetime(df["lastOrderDate"], errors="coerce")
        if "renewalDate" in df.columns:
            df["renewalDate"] = pd.to_datetime(df["renewalDate"], errors="coerce")

        df["Month"] = month_date_str
        csv_filename = os.path.join(section_dir, f"advocare_{section}_{month_date_str}.csv")
        df.to_csv(csv_filename, index=False)
        print(f"✅ Saved report to {csv_filename}")

    except Exception as e:
        print(f"❌ Unexpected error: {e}")

    try:
        driver.quit()
    except Exception as e:
        print(f"⚠️ Driver cleanup failed: {e}")
