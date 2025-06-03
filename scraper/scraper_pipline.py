import pandas as pd

from utils.path_manager import path_manager
from scraper.utils.generic_tools import login_to_advocare
from scraper.utils.reports_tools import (
    navigate_to_reports, switch_to_reports_tab, navigate_to_section, scrape_section
)
from scraper.utils.orders_tools import (
    navigate_to_orders, get_latest_customers, scrape_customer_orders,
    scrape_order_details as detail_scraper, filter_unprocessed_orders
)
from scraper.utils.metrics_builder import build_customer_profiles

def scrape_my_customers(username, password, proxy_config, debug=False, log_func=print, headless=False):
    log_func("🔐 Logging in for My Customers...")
    driver = login_to_advocare(username, password, proxy_config, headless=headless)
    log_func("✅ Login successful.")
    navigate_to_reports(driver)
    log_func("📄 Navigated to reports.")
    switch_to_reports_tab(driver)
    log_func("🪟 Switched to reports tab.")
    navigate_to_section(driver, "customers")
    log_func("📂 Navigated to 'My Customers' section.")
    scrape_section(driver, "customers", debug=debug)
    log_func("📊 Scraping completed.")
    driver.quit()
    log_func("✅ My Customers scraped and browser closed.")

def scrape_new_customers(username, password, proxy_config, debug=False, log_func=print, headless=False):
    log_func("🔐 Logging in for New Customers...")
    driver = login_to_advocare(username, password, proxy_config, headless=headless)
    log_func("✅ Login successful.")
    navigate_to_reports(driver)
    log_func("📄 Navigated to reports.")
    switch_to_reports_tab(driver)
    log_func("🪟 Switched to reports tab.")
    navigate_to_section(driver, "new_customers")
    log_func("📂 Navigated to 'New Customers' section.")
    scrape_section(driver, "new_customers", debug=debug)
    log_func("📊 Scraping completed.")
    driver.quit()
    log_func("✅ New Customers scraped and browser closed.")

def scrape_pcs_tracker(username, password, proxy_config, debug=False, log_func=print, headless=False):
    log_func("🔐 Logging in for Discount Tracker...")
    driver = login_to_advocare(username, password, proxy_config, headless=headless)
    log_func("✅ Login successful.")
    navigate_to_reports(driver)
    log_func("📄 Navigated to reports.")
    switch_to_reports_tab(driver)
    log_func("🪟 Switched to reports tab.")
    navigate_to_section(driver, "pcs_tracker")
    log_func("📂 Navigated to 'PCS Tracker' section.")
    scrape_section(driver, "pcs_tracker", debug=debug)
    log_func("📊 Scraping completed.")
    driver.quit()
    log_func("✅ Discount Tracker scraped and browser closed.")

def scrape_preferred_orders(my_customers_file, new_customers_file, username, password, proxy_config, debug=False, log_func=print, headless=False):
    log_func("🔐 Logging in for Preferred Orders...")
    driver = login_to_advocare(username, password, proxy_config, headless=headless)
    log_func("✅ Login successful.")

    customer_names = []

    if my_customers_file and path_manager.get_path(my_customers_file).exists():
        customer_names += get_latest_customers(my_customers_file)
        log_func(f"📂 Loaded {my_customers_file}")
    else:
        log_func("⚠️ My Customers file missing or empty — skipping.")

    if new_customers_file and path_manager.get_path(new_customers_file).exists():
        customer_names += get_latest_customers(new_customers_file)
        log_func(f"📂 Loaded {new_customers_file}")
    else:
        log_func("⚠️ New Customers file missing or empty — skipping.")

    if not customer_names:
        log_func("❌ No customer names found to scrape orders. Aborting.")
        driver.quit()
        return None

    log_func(f"👥 Total customer names to search: {len(customer_names)}")
    navigate_to_orders(driver, "preferred_orders")
    log_func("📦 Navigated to 'Preferred Orders' section.")
    scrape_customer_orders(driver, "preferred_orders", customer_names, debug=debug)
    log_func("📊 Scraping completed.")
    driver.quit()
    log_func("✅ Preferred Orders scraped and browser closed.")

def scrape_retail_orders(my_customers_file, new_customers_file, username, password, proxy_config, debug=False, log_func=print, headless=False):
    log_func("🔐 Logging in for Retail Orders...")
    driver = login_to_advocare(username, password, proxy_config, headless=headless)
    log_func("✅ Login successful.")

    customer_names = []

    if my_customers_file and path_manager.get_path(my_customers_file).exists():
        customer_names += get_latest_customers(my_customers_file)
        log_func(f"📂 Loaded {my_customers_file}")
    else:
        log_func("⚠️ My Customers file missing or empty — skipping.")

    if new_customers_file and path_manager.get_path(new_customers_file).exists():
        customer_names += get_latest_customers(new_customers_file)
        log_func(f"📂 Loaded {new_customers_file}")
    else:
        log_func("⚠️ New Customers file missing or empty — skipping.")

    if not customer_names:
        log_func("❌ No customer names found to scrape orders. Aborting.")
        driver.quit()
        return None

    log_func(f"👥 Total customer names to search: {len(customer_names)}")
    navigate_to_orders(driver, "retail_orders")
    log_func("📦 Navigated to 'Retail Orders' section.")
    scrape_customer_orders(driver, "retail_orders", customer_names, debug=debug)
    log_func("📊 Scraping completed.")
    driver.quit()
    log_func("✅ Retail Orders scraped and browser closed.")

def scrape_order_details(preferred_orders_file, retail_orders_file, username, password, proxy_config, debug=False, log_func=print, headless=False):
    log_func("📦 Preparing to scrape Order Details...")
    df_pref = pd.read_csv(preferred_orders_file)
    df_retail = pd.read_csv(retail_orders_file)

    order_ids = []
    if "Order Number" in df_pref:
        order_ids += df_pref["Order Number"].dropna().astype(str).tolist()
    if "Order Number" in df_retail:
        order_ids += df_retail["Order Number"].dropna().astype(str).tolist()

    log_func(f"🧹 Filtering {len(order_ids)} order IDs...")
    order_ids = filter_unprocessed_orders(order_ids)
    log_func(f"🔍 {len(order_ids)} order IDs remaining to scrape.")

    driver = login_to_advocare(username, password, proxy_config, headless=headless)
    log_func("✅ Login successful. Starting detail scrape...")
    detail_scraper(order_ids, driver, debug=debug)
    log_func("📊 Order detail scraping completed.")
    driver.quit()
    log_func("✅ Order Details scraped and browser closed.")

def generate_profile_and_tracker(
    my_customers, new_customers, preferred_orders, 
    retail_orders, order_details, discount_file,
    log_func=print
):
    log_func("📊 Building customer profiles and updating segmentation log...")
    month_str = pd.Timestamp.now().strftime("%m_%Y")

    build_customer_profiles(
        my_customers,
        new_customers,
        preferred_orders,
        retail_orders,
        order_details,
        discount_file,
        month_str
    )

    #update_persistent_tracker(profile_df, month_str)
    log_func("✅ Customer profiles pipeline complete.")
