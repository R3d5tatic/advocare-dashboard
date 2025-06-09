import pandas as pd
import datetime

from utils.path_manager import path_manager
from .generic_tools import close_popups, wait_for_ajax, flatten_kendo_record
from .stealth_tools import random_human_delay
from .browser_driver import patch_all_tabs_sleep

REPORTS = {
    "customers": {"link": "/en-us/MyCustomer"},
    "new_customers": {"link": "/en-us/NewCustomers"},
    "pcs_tracker": {"link": "/en-us/TeamPCQualTracker"},
}

async def navigate_to_reports(tab):
    await close_popups(tab)
    btn = await tab.select("button[aria-controls='account-details-7'], button[aria-controls='accounts-detail-btn-7']")
    await btn.click()
    print("✅ Reports accordion expanded.")
    panel_id = "account-details-7" if await tab.select("#account-details-7") else "accounts-detail-btn-7"
    link = await tab.select(f"div#{panel_id} a.b-account_subnav-link[target='_blank']")
    await link.click()
    await tab.sleep(random_human_delay(5, 8))
    print("✅ Clicked 'All Reports' (new tab opened).")

async def switch_to_reports_tab(browser):
    patch_all_tabs_sleep(browser)
    if len(browser.tabs) >= 2:
        tab = browser.tabs[1]
        await tab.bring_to_front()
        print("🔄 Switched to Reports tab via index.")
        return tab
    print("❌ Expected second tab not found. Defaulting to last tab.")
    return browser.tabs[-1]

async def go_back_to_reports_page(tab):
    await tab.back()
    await tab.sleep(random_human_delay(3, 5))
    print("🔙 Returned to All Reports menu.")

async def navigate_to_section(tab, section):
    await close_popups(tab)
    href = REPORTS[section]["link"]
    btn = await tab.select(f"a.ReportButton[href='{href}']")
    await btn.click()
    await tab.sleep(random_human_delay(5, 8))
    print(f"✅ Navigated to {href}")

async def get_latest_month(tab):
    sel = await tab.select("select#selectMonth")
    opts = await sel.query_selector_all("option")
    if not opts:
        raise ValueError("No month options found in #selectMonth")
    await opts[0].update()
    visible_text = opts[0].text.strip()
    print(f"🕒 Latest month text: {visible_text}")
    return visible_text

async def scrape_pcs_tracker(tab, section, month_date_str):
    try:
        print("🔍 Waiting for PCS Tracker grid to load…")
        await wait_for_ajax(tab)

        records = await tab.evaluate("""
            (() => {
                var grid = $("#grid").data("kendoGrid");
                if (!grid) return [];
                return grid.dataSource.view().map(item => item.toJSON());
            })();
        """)

        if not records:
            print("⚠️ No records found in PCS Tracker.")
            return

        records = [flatten_kendo_record(r) for r in records]
        df = pd.json_normalize(records)

        # Optional: Convert date fields
        for col in ["startDate", "renewalDate", "startDateNoTime", "renewalDateNoTime"]:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")

        df["Month"] = month_date_str
        csv_path = path_manager.get_path("data", f"advocare_{section}_{month_date_str}.csv")
        df.to_csv(csv_path, index=False)
        print(f"✅ Saved PCS Tracker to {csv_path}")
        return csv_path

    except Exception as e:
        print(f"❌ PCS Tracker error: {e}")

async def scrape_section(tab, section):
    if section not in REPORTS:
        print(f"Unsupported section: {section}")
        return
    
    current_dt = datetime.datetime.now()
    month_date_str = current_dt.strftime("%m_%Y")

    if section == "pcs_tracker":
        cvs_path = await scrape_pcs_tracker(tab, section, month_date_str)
        return cvs_path

    try:
        latest_month = await get_latest_month(tab)
        month_date_str = latest_month.replace("/", "_")
        print(f"🕒 Selecting latest month {latest_month}…")

        opts = await tab.query_selector_all("#selectMonth option")
        for opt in opts:
            await opt.update()
            if opt.text.strip() == latest_month:
                await opt.select_option()
                print(f"✅ Selected month: {latest_month}")
                break
        else:
            print(f"❌ Month {latest_month} not found in options")

        await wait_for_ajax(tab)

        print("🔍 Extracting grid records…")
        records = await tab.evaluate("""
            (() => {
                const grid = $("#grid").data("kendoGrid");
                if (!grid) return [];
                return grid.dataSource.view().map(item => {
                    const raw = item.toJSON();
                    raw.lastOrderDate = item.lastOrderDate instanceof Date
                        ? item.lastOrderDate.toISOString()
                        : (typeof item.lastOrderDate === 'string' ? item.lastOrderDate : null);
                    return raw;
                });
            })();
        """)
        if not isinstance(records, list):
            print("❌ tab.evaluate returned non-list:", records)
            return
        print(f"↳ Retrieved {len(records)} rows for {month_date_str}")
        if not records:
            print("⚠️ No data in grid.")
            return
        
        records = [flatten_kendo_record(r) for r in records]
        df = pd.json_normalize(records)
        for col in ["lastOrderDate", "renewalDate"]:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")

        df["Month"] = month_date_str
        csv_path = path_manager.get_path("data", f"advocare_{section}_{month_date_str}.csv")
        df.to_csv(csv_path, index=False)
        print(f"✅ Saved report to {csv_path}")
        return csv_path

    except Exception as e:
        print(f"❌ Unexpected error: {e}")
