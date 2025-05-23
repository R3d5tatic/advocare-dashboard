import os
import time
import pandas as pd

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from utils.generic_tools import close_popups, wait_for_ajax

# shared helpers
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
    """
    Expands the Reports accordion and clicks 'All Reports', opening a new tab.
    """
    
    time.sleep(1)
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

## GENERIC REPORTS PAGE UTILS ##
def navigate_to_section(driver, section):
    time.sleep(1)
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

## GENERIC SECTION UTILS ##
def scrape_section(driver, section, debug=False):
    time.sleep(1)
    close_popups(driver)

    if section not in REPORTS:
        print(f"Unsupported section: {section}")
        return
    
    out_filename = REPORTS[section].get("out")
    section_dir = os.path.join("data/metrics", section)
    os.makedirs(section_dir, exist_ok=True)

    # 🟩 Special handling for PCS Tracker – static table, no month dropdown
    if section == "pcs_tracker":
        try:
            print("🔍 Waiting for PCS Tracker grid to load...")
            wait_for_ajax(driver)

            records = driver.execute_script("""
                var grid = $("#grid").data("kendoGrid");
                return grid ? grid.dataSource.data().map(item => item.toJSON()) : [];
            """)
            print(f"    ↳ Retrieved {len(records)} rows from PCS Tracker")

            if not records:
                print("⚠️ No records found in PCS Tracker.")
                return

            df = pd.json_normalize(records)
            csv_path = os.path.join(section_dir, out_filename)
            df.to_csv(csv_path, index=False)
            print(f"✅ Saved PCS Tracker data to {csv_path}")
        except Exception as e:
            print(f"❌ Failed to extract PCS Tracker data: {e}")
        return

    # 🟨 Default multi-month scraping for other report types
    try:
        months, sel = get_months(driver)
        if debug:
            months = months[:1]

        all_dfs = []
        month_map = extract_month_map(driver)

        for month in months:
            print(f"🕒 Selecting month {month}…")
            driver.execute_script(
                "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('change'));",
                sel, month
            )
            print("🚀 Month selected, waiting for data...")
            wait_for_ajax(driver)

            try:
                print("🔍 Checking grid data...")
                records = driver.execute_script("""
                    var grid = $("#grid").data("kendoGrid");
                    return grid ? grid.dataSource.data().map(item => item.toJSON()) : [];
                """)
                print(f"    ↳ Retrieved {len(records)} rows for {month}")

                if not records:
                    print("⚠️ No records found for this month.")
                    continue

                month_date_str = month_map.get(str(month), "Unknown_Month")
                csv_filename = os.path.join(section_dir, f"advocare_{section}_{month_date_str}.csv")
                df = pd.json_normalize(records)
                df["Month"] = month_date_str
                df.to_csv(csv_filename, index=False)
                print(f"✅ Saved month {month_date_str} data to {csv_filename}")
                all_dfs.append(df)

            except Exception as e:
                print(f"❌ Failed to access grid data for month {month}: {e}")
                continue

        if not all_dfs:
            print("⚠️ No data scraped.")
        else:
            print(f"🎉 Completed scraping and saved all monthly files in {section_dir}")

    except Exception as e:
        print(f"❌ Unexpected error during scraping: {e}")

    # Clean up driver safely
    try:
        driver.quit()
    except Exception as e:
        print(f"⚠️ Driver cleanup failed: {e}")


def extract_month_map(driver):
    """
    Extracts the mapping of month ID to readable month date from the month dropdown.
    """
    month_map = {}
    month_options = driver.execute_script("""
        return Array.from(document.querySelectorAll("#selectMonth option")).map(opt => ({
            id: opt.value,
            text: opt.textContent.trim()
        }));
    """)

    for month in month_options:
        month_id = month["id"]
        month_text = month["text"]
        month_map[month_id] = month_text.replace("/", "_")

    print(f"📅 Extracted Month Map: {month_map}")
    return month_map

def switch_to_reports_tab(driver):
    close_popups(driver)

    # Capture original tab
    original_handle = driver.current_window_handle

    # Wait for new tab, then switch
    WebDriverWait(driver, 10).until(EC.number_of_windows_to_be(2))
    for handle in driver.window_handles:
        if handle != original_handle:
            driver.switch_to.window(handle)
            print("🔄 Switched to the All Reports tab.")
            break