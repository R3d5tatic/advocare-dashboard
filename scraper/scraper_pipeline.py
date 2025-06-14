import os
import sys
import argparse
import signal
import platform

def reap_zombie_children(signum, frame):
    import os
    try:
        while True:
            pid, _ = os.waitpid(-1, os.WNOHANG)
            if pid == 0:
                break
    except ChildProcessError:
        pass

# Only set SIGCHLD handler on Unix-like OSes
if platform.system() != "Windows":
    signal.signal(signal.SIGCHLD, reap_zombie_children)

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))) #TODO: fix this skib workaround

import pandas as pd
import asyncio

from datetime import datetime

from utils.env_state_manager import load_env
from utils.path_manager import path_manager

from utils.log_writer import make_dual_logger
from scraper.utils.browser_driver import shutdown_browser
from scraper.utils.metrics_builder import build_customer_profiles
from scraper.utils.generic_tools import (
    login_to_advocare,
    get_latest_customers,
    filter_unprocessed,
    get_latest_file
)
from scraper.utils.reports_tools import (
    navigate_to_reports, 
    switch_to_reports_tab, 
    navigate_to_section, 
    scrape_section,
    go_back_to_reports_page
)
from scraper.utils.orders_tools import (
    navigate_to_orders, 
    scrape_customer_orders,
    scrape_order_details, 
)

async def scrape_reports_batch(
        username, 
        password, 
        proxy_config, 
        headless=False, 
        log_func=print, 
):
    log_func("🔐 Launching browser and logging in...")
    browser, tab = await login_to_advocare(username, password, proxy_config, headless=headless)
    if not browser or not tab:
        log_func("❌ Login failed.")
        return {}

    try:
        log_func("📡 Navigating to Reports page...")
        await navigate_to_reports(tab)
        log_func("✅ Arrived at Reports page.")
        
        tab = await switch_to_reports_tab(browser)
        log_func("🧭 Switched to Reports tab.")

        # Use user-provided sections or default
        sections = ["customers", "new_customers", "pcs_tracker"]

        for section in sections:
            log_func(f"➡️ Preparing to scrape section: `{section}`")

            try:
                if section != "customers":
                    log_func("↩️ Returning to reports menu...")
                    await go_back_to_reports_page(tab)
                    log_func("✅ Returned to reports menu.")

                log_func(f"🔍 Navigating to `{section}` section...")
                await navigate_to_section(tab, section)
                log_func(f"📥 Scraping `{section}` data...")

                path = await scrape_section(tab, section)

                if path:
                    log_func(f"✅ Saved `{section}` data to {path}")
                else:
                    log_func(f"⚠️ No data returned from `{section}` scrape.")
            except Exception as e:
                log_func(f"❌ Failed to scrape {section}: {type(e).__name__}: {e}")
    finally:
        await shutdown_browser(browser, log_func=log_func)

async def scrape_all_customer_orders(
    my_customers_file,
    new_customers_file,
    username,
    password,
    proxy_config,
    headless=False,
    debug=False,
    debug_limit=10,
    log_func=print,
    sub_menu=None,
    _retry=False
):
    if _retry:
        log_func("🔁 Retrying scrape_all_customer_orders due to session timeout...")

    log_func("🔐 Launching browser and logging in...")
    browser, tab = await login_to_advocare(username, password, proxy_config, headless=headless)
    if not browser or not tab:
        log_func("❌ Login failed.")
        return

    sub_menu = sub_menu or ["preferred_orders", "retail_orders"]
    for menu in sub_menu:
        # ⛏ Rebuild full customer list per menu
        customer_names = []
        for file_label, file_path in [("My Customers", my_customers_file), ("New Customers", new_customers_file)]:
            if file_path and path_manager.get_path(file_path).exists():
                customer_names += get_latest_customers(file_path)
                log_func(f"📂 Loaded {file_label} file: {file_path}")
            else:
                log_func(f"⚠️ {file_label} file missing or empty — skipping.")

        if not customer_names:
            log_func(f"❌ No customer names found to scrape orders for {menu}. Skipping.")
            continue

        # 🔍 Filter by output path for this menu
        output_path = f"data/advocare_{menu}_{pd.Timestamp.now().strftime('%m_%Y')}.csv"
        filtered_names = filter_unprocessed(customer_names, "Customer Name", output_path)

        if not filtered_names:
            log_func(f"✅ All {menu.replace('_', ' ')} already scraped. Nothing to do.")
            continue

        log_func(f"👥 Total customer names to search for {menu}: {len(filtered_names)}")

        success = await navigate_to_orders(tab, menu, log_func=log_func)

        if not success:
            log_func(f"❌ Could not navigate to {menu} page.")
            await shutdown_browser(browser, log_func)
            return

        result = await scrape_customer_orders(
            tab,
            menu,
            customer_names=filtered_names,  # ✅ Pass filtered list
            debug=debug,
            debug_limit=debug_limit,
            log_func=log_func
        )

        if result == "session_expired":
            await shutdown_browser(browser, log_func)
            return await scrape_all_customer_orders(
                my_customers_file,
                new_customers_file,
                username,
                password,
                proxy_config,
                headless,
                debug,
                debug_limit,
                log_func,
                sub_menu=sub_menu,
                _retry=True
            )

        log_func(f"📊 {menu.replace('_', ' ').title()} scraping completed.")

    await shutdown_browser(browser, log_func)
    log_func("✅ All customer orders scraped and browser closed.")

async def scrape_all_customer_order_details(
    preferred_orders_file,
    retail_orders_file,
    username,
    password,
    proxy_config,
    headless=False,
    debug=False,
    debug_limit=10,
    log_func=print,
):
    log_func("📦 Preparing to scrape Order Details...")

    order_ids = []

    if preferred_orders_file and path_manager.get_path(preferred_orders_file).exists():
        df_pref = pd.read_csv(preferred_orders_file)
        if "Order Number" in df_pref:
            order_ids += df_pref["Order Number"].dropna().astype(str).tolist()
        log_func(f"📂 Loaded preferred orders file: {preferred_orders_file}")
    else:
        log_func(f"⚠️ Preferred orders file not found: {preferred_orders_file}")

    if retail_orders_file and path_manager.get_path(retail_orders_file).exists():
        df_retail = pd.read_csv(retail_orders_file)
        if "Order Number" in df_retail:
            order_ids += df_retail["Order Number"].dropna().astype(str).tolist()
        log_func(f"📂 Loaded retail orders file: {retail_orders_file}")
    else:
        log_func(f"⚠️ Retail orders file not found: {retail_orders_file}")

    # Filter previously scraped orderIDs
    scrape_month = datetime.now().strftime("%m_%Y")
    order_details_path = path_manager.get_path("data", f"order_details_{scrape_month}.csv")
    log_func(f"🧹 Filtering {len(order_ids)} order IDs...")
    order_ids = filter_unprocessed(order_ids, "orderID", order_details_path)
    log_func(f"🔍 {len(order_ids)} order IDs remaining to scrape.")

    if not order_ids:
        log_func("✅ All order details already scraped. Nothing to do.")
        return

    # Start scraping
    browser, tab = await login_to_advocare(username, password, proxy_config, headless=headless)
    if not browser or not tab:
        log_func("❌ Login failed.")
        return

    log_func("✅ Login successful. Starting detail scrape...")
    await scrape_order_details(tab, order_details_path, order_ids, debug, debug_limit, log_func)
    log_func("📊 Order detail scraping completed.")

    await shutdown_browser(browser, log_func)
    log_func("✅ Browser closed.")

def generate_profiles(
    my_customers, 
    new_customers, 
    pcs_tracker,
    preferred_orders, 
    retail_orders, 
    order_details, 
    log_func=print
):
    log_func("📊 Building customer profiles and updating segmentation log...")
    month_str = pd.Timestamp.now().strftime("%m_%Y")

    # Check required files
    required_files = {
        "My Customers": my_customers,
        "Preferred Orders": preferred_orders,
        "Order Details": order_details,
        "Discount Tracker": pcs_tracker,
    }

    missing_required = False
    for label, path in required_files.items():
        if not path or not path_manager.get_path(path).exists():
            log_func(f"❌ Missing required file: {label} — {path}")
            missing_required = True

    if missing_required:
        log_func("⛔ Aborting profile generation due to missing files.")
        return

    # Optional retail_orders
    if not retail_orders or not path_manager.get_path(retail_orders).exists():
        log_func(f"⚠️ Retail Orders file missing — skipping enrichment: {retail_orders}")
        retail_orders = None

    # Optional new_customers file
    if not new_customers or not path_manager.get_path(new_customers).exists():
        log_func(f"⚠️ New Customers file missing — skipping enrichment: {new_customers}")
        new_customers = None

    build_customer_profiles(
        my_customers,
        new_customers,
        preferred_orders,
        retail_orders,
        order_details,
        pcs_tracker,
        month_str
    )

    log_func("✅ Customer profiles pipeline complete.")

async def run_all(headless=True, debug=False, debug_limit=10, stage="all", only=""):
    log_func = make_dual_logger(streamlit_enabled=False)

    # === Load creds and proxy config from .env ===
    username = os.getenv("ADVOCARE_USERNAME")
    password = os.getenv("ADVOCARE_PASSWORD")
    proxy_config = {
        "user": os.getenv("PROXY_USER"),
        "pass": os.getenv("PROXY_PASS"),
        "host": os.getenv("PROXY_HOST"),
        "port": os.getenv("PROXY_PORT", "33335"),
    }

    if stage in ("1", "all"):
        log_func("=== [1] Scraping Reports ===")
        await scrape_reports_batch(username, password, proxy_config, headless, log_func=log_func)

    my_customers = get_latest_file("data", "advocare_customers")
    new_customers = get_latest_file("data", "advocare_new_customers")
    pcs_tracker = get_latest_file("data", "advocare_pcs_tracker")

    if stage in ("2", "all"):
        log_func("=== [2] Scraping Customer Orders ===")
        sub_menus = only.split(",") if only else None
        await scrape_all_customer_orders(
            my_customers_file=my_customers,
            new_customers_file=new_customers,
            username=username,
            password=password,
            proxy_config=proxy_config,
            headless=headless,
            debug=debug,
            debug_limit=debug_limit,
            log_func=log_func,
            sub_menu=sub_menus
        )

    preferred_orders = get_latest_file("data", "advocare_preferred_orders")
    retail_orders = get_latest_file("data", "advocare_retail_orders")

    if stage in ("3", "all"):
        log_func("=== [3] Scraping Order Details ===")
        await scrape_all_customer_order_details(
            preferred_orders_file=preferred_orders,
            retail_orders_file=retail_orders,
            username=username,
            password=password,
            proxy_config=proxy_config,
            headless=headless,
            debug=debug,
            debug_limit=debug_limit,
            log_func=log_func
        )

    order_details = get_latest_file("data", "order_details")

    if stage in ("4", "all"):
        log_func("=== [4] Generating Customer Profiles ===")
        generate_profiles(
            my_customers=my_customers,
            new_customers=new_customers,
            pcs_tracker=pcs_tracker,
            preferred_orders=preferred_orders,
            retail_orders=retail_orders,
            order_details=order_details,
            log_func=log_func
        )

if __name__ == "__main__":
    load_env()

    parser = argparse.ArgumentParser(description="Run AdvoCare scraping pipeline.")
    parser.add_argument("--stage", default="all", help="Pipeline stage to run: 1, 2, 3, 4, or 'all'")
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    parser.add_argument("--debug-limit", type=int, default=10, help="Limit number of items in debug mode")
    parser.add_argument("--only", type=str, default="", help="Only run specific sub_menus in stage 2 (comma-separated: preferred_orders,retail_orders)")

    args = parser.parse_args()

    asyncio.run(run_all(
        headless=args.headless,
        debug=args.debug,
        debug_limit=args.debug_limit,
        stage=args.stage.lower()
    ))