import os
import time
import pandas as pd
import random

from tqdm import tqdm
from datetime import datetime
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from .generic_tools import close_popups
from .stealth_tools import random_human_delay

ORDERS = {
    "my_orders": "/orders",
    "preferred_orders": "/pchistory",
    "retail_orders": "/retailhistory"
}

def get_latest_customers(latest_file: str):
    """
    Extracts and returns customer names from the most recent month.
    """

    df = pd.read_csv(latest_file)
    
    # Ensure names are formatted as FIRSTNAME LASTNAME
    if 'fullName' not in df.columns:
        print("❌ 'fullName' column not found in the file.")
        return []

    # Convert 'LASTNAME, FIRSTNAME' to 'FIRSTNAME LASTNAME'
    customer_names = df['fullName'].dropna().apply(lambda x: " ".join(reversed(x.split(", "))).upper().strip())
    print(f"✅ Extracted {len(customer_names)} customer names.")
    
    return list(customer_names.unique())

def navigate_to_orders(driver, sub_menu):
    """
    Navigates to Orders section and allows searching for specific customer.
    """
    
    random_human_delay()
    close_popups(driver)

    print(f"✅ Navigating to {sub_menu} page...")
    driver.get(f"https://advocare.com{ORDERS[sub_menu]}")
    time.sleep(random.uniform(2, 3.5))  # randomized wait to simulate page load

def search_customer_orders(driver, customer_name):
    """
    Searches for a customer by name in the orders page.
    Returns True if results are ready to scrape.
    """
    print(f"🔍 Searching for orders of {customer_name}...")

    try:
        search_form = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "form.b-search_input.b-history_search-form"))
        )
        search_input = search_form.find_element(By.CSS_SELECTOR, "input#order-history-search-input")
        search_button = search_form.find_element(By.CSS_SELECTOR, "button.history_search-submit")

        search_input.clear()
        random_human_delay(0.1, 0.3)
        search_input.send_keys(customer_name)
        random_human_delay(0.2, 0.4)
        search_button.click()
        random_human_delay(1.5, 2.5)
        print(f"✅ Submitted search for: {customer_name}")
    except Exception as e:
        print(f"❌ Search form error for {customer_name}: {e}")
        return False

    try:
        total_elem = driver.find_element(By.CSS_SELECTOR, "span.b-history_search-total")
        if "0 orders" in total_elem.text:
            print(f"⚠️ {customer_name} has 0 orders — skipping.")
            return False
    except:
        pass

    try:
        WebDriverWait(driver, 8).until(
            EC.presence_of_element_located((
                By.XPATH, "//div[contains(@class, 'b-account_info-body')]//span[contains(@class, 'm-customer')]"
            ))
        )
        return True
    except TimeoutException:
        print(f"⚠️ No personalized results loaded for {customer_name} — skipping.")
        return False

def scrape_customer_orders(driver, sub_menu, customer_names, debug=False):
    """
    Scrapes orders into a CSV file.
    Uses CSV cache to skip already processed customers.
    """
    if debug:
        print("🔧 DEBUG MODE: Limiting to first 3 customers.")
        customer_names = customer_names[:3]

    month_year = pd.Timestamp.now().strftime("%m_%Y")
    output_file = f"data/metrics/orders/advocare_{sub_menu}_{month_year}.csv"
    customer_names = filter_unprocessed_customers(customer_names, output_file)

    print(f"🔍 Scraping orders for {len(customer_names)} customers...")
    all_orders = []

    for customer_name in tqdm(customer_names, desc="Scraping Orders", ncols=80):
        try:
            if not search_customer_orders(driver, customer_name):
                continue

            # Wait for page and load all paginated results
            time.sleep(1)
            load_all_order_pages(driver)

            order_list = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div.b-history-order_list"))
            )
            order_sections = order_list.find_elements(
                By.CSS_SELECTOR, "section.b-account_info.m-card[data-tau='orders_order']"
            )
            if not order_sections:
                print(f"⚠️ No orders found for {customer_name}.")
                continue

            for section in order_sections:
                try:
                    try:
                        order_number = section.find_element(By.XPATH, ".//a[contains(@href, '/orderdetails/?orderID=')]").text.strip()
                    except:
                        order_number = section.find_element(By.XPATH, ".//li[.//span[contains(text(), 'Order number')]]//span[contains(@class, 'b-card-value')]").text.strip()
                    total = section.find_element(By.XPATH, ".//li[contains(., 'Order Total')]/span[@class='b-card-value']").text.strip()
                    qv = section.find_element(By.XPATH, ".//li[contains(@class, 'm-price')]//span[@class='b-card-value']").text.strip()
                    date = section.find_element(By.XPATH, ".//li[contains(., 'Placed')]/span[@class='b-card-value']").text.strip()
                    try:
                        status = section.find_element(By.XPATH, ".//li[contains(., 'Status')]/span[@class='b-card-value']").text.strip()
                    except:
                        status = "N/A"

                    all_orders.append({
                        "Customer Name": customer_name,
                        "Order Number": order_number,
                        "Total": total,
                        "QV": qv,
                        "Date": date,
                        "Status": status
                    })

                except Exception as e:
                    print(f"❌ Error scraping order for {customer_name}: {e}")
                    continue

        except Exception as e:
            print(f"❌ Error processing {customer_name}: {e}")
            continue

    if all_orders:
        df = pd.DataFrame(all_orders)
        df.to_csv(output_file, mode="a", index=False, header=not os.path.exists(output_file))
        print(f"✅ Saved {len(all_orders)} orders to {output_file}")
    else:
        print("⚠️ No new orders found.")

def scrape_order_details(order_ids, driver, delay=1.5, debug=False):
    """
    Scrapes customerType + product info for each order ID using an existing driver.
    Appends to order_details.csv. Honors debug mode to limit to 3 orders.
    """

    scrape_month = datetime.now().strftime("%m_%Y")  # e.g., "05_2025"
    ORDER_DETAILS_CSV = f"data/metrics/order_details/order_details_{scrape_month}.csv"
    os.makedirs(os.path.dirname(ORDER_DETAILS_CSV), exist_ok=True)

    if debug:
        print("🧪 Debug mode: limiting to first 3 orderIDs.")
        order_ids = order_ids[:3]

    all_rows = []

    for order_id in tqdm(order_ids, desc="Scraping Orders", unit="order"):
        try:
            url = f"https://www.advocare.com/orderdetails/?orderID={order_id}"
            driver.get(url)
            random_human_delay(delay, delay + 1)

            customer_type = "N/A"
            try:
                customer_type_elem = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((
                        By.XPATH,
                        "//li[span[contains(text(), 'Customer Type')]]/span[@class='b-card-value']"
                    ))
                )
                customer_type = customer_type_elem.text.strip()
            except TimeoutException:
                print(f"⚠️ Customer Type not found for {order_id}")

            products = driver.find_elements(By.XPATH, "//section[contains(@class, 'b-minicart_product-inner')]")
            if not products:
                print(f"⚠️ No products found for order {order_id}")
                continue

            for product in products:
                try:
                    name = product.find_element(By.XPATH, ".//h3[contains(@class, 'b-minicart_product-title')]").text.strip()

                    try:
                        unit_price = product.find_element(By.XPATH, ".//span[@class='b-price-item m-sale']").text.strip().replace("$", "")
                    except:
                        unit_price = ""

                    try:
                        retail_price = product.find_element(By.XPATH, ".//span[@class='b-price-item_old']").text.strip().replace("$", "")
                    except:
                        retail_price = ""

                    try:
                        promo = product.find_element(By.XPATH, ".//div[contains(@class, 'b-product_title-promotion_message')]").text.strip()
                    except:
                        promo = ""

                    all_rows.append({
                        "orderID": order_id,
                        "customerType": customer_type,
                        "productName": name,
                        "unitPrice": unit_price,
                        "retailPrice": retail_price,
                        "promotion": promo
                    })
                except Exception as e:
                    print(f"❌ Error extracting product in order {order_id}: {e}")

        except Exception as e:
            print(f"❌ Failed to scrape order {order_id}: {e}")

    if all_rows:
        df = pd.DataFrame(all_rows)
        write_header = not os.path.exists(ORDER_DETAILS_CSV)
        df.to_csv(ORDER_DETAILS_CSV, mode='a', index=False, header=write_header)
        print(f"✅ Appended {len(all_rows)} products to {ORDER_DETAILS_CSV}")
    else:
        print("⚠️ No order details were written.")

def filter_unprocessed_orders(order_ids, output_csv="data/metrics/order_details/order_details.csv"):
    """
    Filters out order IDs that already exist in the order_details CSV.
    """
    if not os.path.exists(output_csv):
        return order_ids

    existing_df = pd.read_csv(output_csv)
    if "orderID" not in existing_df.columns:
        return order_ids

    already_scraped = set(existing_df["orderID"].astype(str))
    remaining = [oid for oid in order_ids if oid not in already_scraped]

    print(f"⚙️ Skipping {len(order_ids) - len(remaining)} already-scraped orders.")
    print(f"🔄 {len(remaining)} orders remaining to scrape.")
    return remaining

def filter_unprocessed_customers(customer_names, output_csv):
    """
    Returns a filtered list of customer names not yet present in the existing order CSV.
    """
    if not os.path.exists(output_csv):
        return customer_names

    existing_df = pd.read_csv(output_csv)
    if "Customer Name" not in existing_df.columns:
        return customer_names

    already_scraped = set(existing_df["Customer Name"].str.upper().str.strip())
    remaining = [name for name in customer_names if name.upper().strip() not in already_scraped]

    print(f"⚙️ Skipping {len(customer_names) - len(remaining)} already-scraped customers.")
    print(f"🔄 {len(remaining)} customers remaining to scrape.")
    return remaining

def load_all_order_pages(driver):
    """
    Clicks the 'Load More' button until all order sections are visible.
    """
    while True:
        try:
            load_more = WebDriverWait(driver, 2).until(
                EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), 'Load')]"))
            )
            driver.execute_script("arguments[0].click();", load_more)
            random_human_delay(1.5, 2.5)
        except TimeoutException:
            break
