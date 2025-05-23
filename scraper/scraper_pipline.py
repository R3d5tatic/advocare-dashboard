import argparse
import os
import pandas as pd

from dotenv import load_dotenv
from utils.reports_tools import ( 
    navigate_to_section, 
    navigate_to_reports, 
    switch_to_reports_tab, 
    scrape_section 
)
from utils.orders_tools import (
    navigate_to_orders, 
    get_latest_customers, 
    scrape_customer_orders,
    scrape_order_details,
    filter_unprocessed_orders,
)
from utils.generic_tools import login_to_advocare, get_latest_file
from utils.metrics_builder import build_customer_tracker

# Load environment variables
load_dotenv()
USERNAME = os.getenv("ADVOCARE_USERNAME")
PASSWORD = os.getenv("ADVOCARE_PASSWORD")

def scrape_advocare_menu(username, password, menu, debug=False):
    driver = login_to_advocare(username, password)
    if not driver:
        return
    
    match menu:
        case 'reports':
            section = input("Enter the section to scrape (customers/new_customers/pcs_tracker): ")
            navigate_to_reports(driver)
            switch_to_reports_tab(driver)
            navigate_to_section(driver, section)
            scrape_section(driver, section, debug=debug)

        case 'orders':
            sub_menu = input("Enter the orders sub-menu (my_orders/preferred_orders/retail_orders): ")
            latest_file = get_latest_file("metrics/customers", "advocare_customers")
            customer_names = get_latest_customers(latest_file)
            if not customer_names:
                print("❌ No customer names found.")
                return
            navigate_to_orders(driver, sub_menu)
            scrape_customer_orders(driver, sub_menu, customer_names, debug=debug)

        case 'order-details':
            print("📦 Extracting order detail product info")
            choice = input("Scrape from (preferred/retail)? ").strip().lower()
            if choice not in ["preferred", "retail"]:
                print("❌ Invalid choice. Use 'preferred' or 'retail'.")
                return

            latest_file = get_latest_file("data/metrics/orders", f"advocare_{choice}_orders")
            if not latest_file:
                return

            df = pd.read_csv(latest_file)

            if "Order Number" not in df.columns:
                print("❌ 'Order Number' column missing from file.")
                return

            order_ids = df["Order Number"].dropna().unique().tolist()

            # Filter out already scraped
            order_ids = filter_unprocessed_orders(order_ids)

            print(f"🔍 Found {len(order_ids)} orders to scrape.")
            scrape_order_details(order_ids, driver, debug=debug)
        case _:
            print("Unknown menu option")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AdvoCare Data Scraper")
    parser.add_argument("--menu", type=str, choices=["reports", "orders", "order-details"], help="Specify the menu to scrape: reports, orders, or order-details")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode (limited scraping for testing)")
    parser.add_argument("--build", action="store_true", help="Build customer_tracker.csv")
    parser.add_argument("--out", type=str, default="data/metrics/customer_profiles.csv", help="Output path for CRM profile")
    args = parser.parse_args()

    if args.build:
        build_customer_tracker(
            customers_file=get_latest_file("data/metrics/customers", "advocare_customers"),
            new_customers_file=get_latest_file("data/metrics/new_customers", "advocare_new_customers"),
            preferred_orders_file=get_latest_file("data/metrics/orders", "advocare_preferred_orders"),
            retail_orders_file=get_latest_file("data/metrics/orders", "advocare_retail_orders"),
            order_details_file=get_latest_file("data/metrics/order_details", "order_details"),
            discount_file="data/metrics/pcs_tracker/advocare_pcs_discount_tracker.csv",
            month_str="05_2025"
        )
    else:
        if not USERNAME or not PASSWORD:
            print("❌ Missing ADVOCARE_USERNAME or ADVOCARE_PASSWORD in .env.")
        else:
            scrape_advocare_menu(USERNAME, PASSWORD, args.menu, debug=args.debug)
