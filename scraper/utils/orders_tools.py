import pandas as pd

from tqdm import tqdm

from utils.path_manager import path_manager
from .stealth_tools import random_human_delay
from .generic_tools import close_popups

ORDERS = {
    "my_orders": "/orders",
    "preferred_orders": "/pchistory",
    "retail_orders": "/retailhistory"
}

async def navigate_to_orders(tab, sub_menu, log_func=print):
    await close_popups(tab)
    await tab.get(url=f"https://www.advocare.com{ORDERS[sub_menu]}")
    await tab.sleep(random_human_delay(2, 3))
    log_func(f"✅ Navigated to {sub_menu} page.")

async def search_customer_orders(tab, customer_name):    
    print(f"🔍 Searching for orders of {customer_name}...")

    # clear search input just in case
    form = None
    for _ in range(3):  # try up to 3 times
        form = await tab.select("form.b-search_input.b-history_search-form")
        if form:
            break
        await tab.sleep(1)

    if not form:
        print(f"❌ Form not found on {tab.url}")
        return False
    
    input_box = await form.query_selector("input#order-history-search-input")
    search_btn = await form.query_selector("button.history_search-submit")
    
    await input_box.focus()
    await input_box.clear_input()

    try:
        # Select "Last 12 Months" from the filter dropdown
        try:
            select_el = await tab.select("select#history-filter")
            options = await select_el.query_selector_all("option")

            target_opt = None
            for opt in options:
                text = opt.text.strip().lower()
                if "last 12 months" in text:
                    target_opt = opt
                    break

            if target_opt:
                await target_opt.select_option()
                await tab.sleep(random_human_delay(.3, .5))

                # Re-select form elements after DOM change
                form = await tab.select("form.b-search_input.b-history_search-form")
                input_box = await form.query_selector("input#order-history-search-input")
                search_btn = await form.query_selector("button.history_search-submit")

                await input_box.focus()
                await input_box.clear_input()

            else:
                print("⚠️ 'Last 12 Months' option not found in dropdown.")
        except Exception as e:
            print(f"⚠️ Failed to select 'Last 12 Months' filter: {e}")

        # Send customer name
        for i, c in enumerate(customer_name):
            await input_box.send_keys(c)
            delay = random_human_delay(0.5, 0.8) if i % 5 == 4 else random_human_delay(0.3, 0.6)
            await tab.sleep(delay)

        await search_btn.click()
        await tab.sleep(random_human_delay(2, 4))

        # Check if any results were returned
        total_elem = await tab.select("span.b-history_search-total")
        if total_elem:
            total_text = total_elem.text.strip().lower()
            if total_text == "0 orders":
                print(f"⚠️ {customer_name} has 0 orders — skipping.")
                return False
            else:
                return True

    except Exception as e:
        print(f"❌ Error searching for {customer_name}: {e}")
        return False

async def extract_order_details(section):
    details = {
        "Order Number": "",
        "Total": "",
        "QV": "",
        "Date": "",
        "Status": "",
        "Tracking Number": ""
    }

    # Loop through each card item
    items = await section.query_selector_all("li.b-card-item")
    
    for item in items:
        label_el = await item.query_selector("span.b-card-label")
        value_el = await item.query_selector("span.b-card-value")

        if not label_el or not value_el:
            continue

        label_text = label_el.text.strip().lower()
        value_text = value_el.text.strip()

        if "order number" in label_text:
            # The actual value is inside an <a> in most cases
            link = await value_el.query_selector("a")
            if link:
                details["Order Number"] = link.text.strip()
        elif "order total" in label_text:
            details["Total"] = value_text
        elif "order qv" in label_text:
            details["QV"] = value_text
        elif "placed" in label_text:
            details["Date"] = value_text
        elif "status" in label_text:
            details["Status"] = value_text
        elif "tracking number" in label_text:
            details["Tracking Number"] = value_text

    return details

async def scrape_customer_orders(tab, sub_menu, customer_names, debug, debug_limit, log_func=print):
    if debug:
        customer_names = customer_names[:debug_limit]
        log_func(f"🧪 Debug mode: limiting to first {debug_limit} customer orders.")

    month_year = pd.Timestamp.now().strftime("%m_%Y")
    output_file = path_manager.get_path("data", f"advocare_{sub_menu}_{month_year}.csv")

    # Filter out customers already scraped
    existing = []
    if output_file.exists():
        existing_df = pd.read_csv(output_file)
        if "Customer Name" in existing_df.columns:
            existing = existing_df["Customer Name"].str.upper().str.strip().tolist()

    customer_names = [n for n in customer_names if n.upper().strip() not in existing]
    print(f"🔍 Scraping orders for {len(customer_names)} customers...")

    all_orders = []

    for customer_name in tqdm(customer_names, desc="Scraping Orders", ncols=80):
        try:
            if not await search_customer_orders(tab, customer_name):
                continue
            
            await load_all_order_pages(tab)
            order_sections = await tab.select_all(selector="section.b-account_info.m-card[data-tau='orders_order']")
            if not order_sections:
                print(f"⚠️ No orders found for {customer_name}.")
                continue

            for section in order_sections:
                try:
                    order_data = await extract_order_details(section)
                    order_data["Customer Name"] = customer_name
                    all_orders.append(order_data)
                except Exception as e:
                    print(f"❌ Error scraping one order section for {customer_name}: {e}")

        except Exception as e:
            print(f"❌ Error processing {customer_name}: {e}")
            continue
    
    if all_orders:
        df = pd.DataFrame(all_orders)
        df.to_csv(output_file, mode="a", index=False, header=not output_file.exists())
        print(f"✅ Saved {len(all_orders)} orders to {output_file}")
    else:
        print("⚠️ No new orders found.")

async def scrape_order_details(tab, order_details_path, order_ids, debug, debug_limit, log_func=print):
    if debug:
        order_ids = order_ids[:debug_limit]
        log_func(f"🧪 Debug mode: limiting to first {debug_limit} orderIDs.")

    all_rows = []

    # 🔥 Warm-up page load
    await tab.get("https://www.advocare.com/account")
    await tab.sleep(random_human_delay(1, 2))

    for order_id in tqdm(order_ids, desc="Scraping Orders", ncols=80):
        try:
            await tab.get(f"https://www.advocare.com/orderdetails/?orderID={order_id}")
            await tab.sleep(random_human_delay(1, 2))

            # Optional validation
            url = await tab.evaluate("window.location.href")
            if f"orderID={order_id}" not in url:
                log_func(f"⚠️ Unexpected redirect or failed navigation for order {order_id}, got URL: {url}")
                continue

            customer_type = "N/A"
            try:
                items = await tab.query_selector_all("li.b-card-item")
                for item in items:
                    label = await item.query_selector("span.b-card-label")
                    value = await item.query_selector("span.b-card-value")
                    if label and "customer type" in label.text.strip().lower():
                        customer_type = value.text.strip() if value else "N/A"
                        break
            except Exception:
                log_func(f"⚠️ Customer Type not found for {order_id}")

            retries = 3
            product_sections = []
            for _ in range(retries):
                await tab.sleep(1.5)
                product_sections = await tab.query_selector_all("section.b-minicart_product-inner")
                if product_sections:
                    break
            if not product_sections:
                log_func(f"⚠️ No products found for order {order_id} after retry.")
                continue

            for section in product_sections:
                try:
                    name_el = await section.query_selector("h3.b-minicart_product-title")
                    price_el = await section.query_selector("div.b-price-item")

                    all_rows.append({
                        "orderID": order_id,
                        "customerType": customer_type,
                        "productName": name_el.text.strip() if name_el else "",
                        "price": price_el.text.strip().replace("$", "") if price_el else "0.00",
                    })
                except Exception as e:
                    log_func(f"❌ Error extracting product for {order_id}: {e}")
        except Exception as e:
            log_func(f"❌ Failed to scrape order {order_id}: {e}")

    if all_rows:
        df = pd.DataFrame(all_rows)
        df.to_csv(order_details_path, mode="a", index=False, header=not order_details_path.exists())
        log_func(f"✅ Appended {len(all_rows)} products to {order_details_path}")
    else:
        log_func("⚠️ No order details were written.")

async def load_all_order_pages(tab, max_clicks=50, log_func=print):
    click_count = 0
    while click_count < max_clicks:
        try:
            load_more_btn = await tab.query_selector("a.b-load_prev.b-button.m-outline")
            if not load_more_btn:
                log_func("✅ No more 'Load 10 More' button found.")
                break

            log_func(f"↻ Clicking 'Load 10 More' (click #{click_count + 1})...")
            await load_more_btn.click()
            click_count += 1
            await tab.sleep(random_human_delay(.8, 1))
        except Exception as e:
            log_func(f"⚠️ Error while clicking 'Load 10 More': {e}")
            break
