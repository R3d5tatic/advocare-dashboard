# 🕷️ AdvoCare Scraper Module

This module automates the data scraping pipeline for the AdvoCare portal. It extracts customer reports, preferred/retail orders, and detailed order product data, then builds enriched customer profiles for downstream email and social media campaigns.

---

## 📁 Directory Structure

```
src/scraper/
├── scraper_pipeline.py        # Main entrypoint for orchestrating the entire scrape pipeline
├── utils/
│   ├── browser_driver.py      # Stealth browser launcher (nodriver)
│   ├── generic_tools.py       # Login, popup removal, grid helpers
│   ├── log_writer.py          # Dual logging (console + file/Streamlit)
│   ├── metrics_builder.py     # Profile building logic
│   ├── orders_tools.py        # Preferred & Retail order scraping logic
│   ├── reports_tools.py       # Customer & PCS tracker scraping logic
│   ├── stealth_tools.py       # Human-like delays, rotating user agents
```

---

## 🚀 Getting Started

### 1. Install dependencies

You must use `uv` (or `pip`) in the `advocare-dashboard` root:

```bash
uv venv
uv pip install -r requirements.txt
```

### 2. Set up environment variables

Create a `.env` file in the root directory with the following:

```env
ADVOCARE_USERNAME=your@email.com
ADVOCARE_PASSWORD=your_password

PROXY_USER=your_proxy_user
PROXY_PASS=your_proxy_pass
PROXY_HOST=proxy_host
PROXY_PORT=33335

SCRAPER_HEADLESS=true
SCRAPER_DEBUG=false
SCRAPER_DEBUG_LIMIT=10
```

---

## 🧠 Core Functions

### `scrape_reports_batch()`

* Logs into AdvoCare
* Navigates to Reports
* Scrapes:

  * `customers`
  * `new_customers`
  * `pcs_tracker`
* Saves them as monthly CSVs in `/data`

### `scrape_all_customer_orders()`

* Loads customer names from latest customer reports
* Scrapes **Preferred** and **Retail** order history for each
* Skips already-scraped names by checking output CSVs

### `scrape_all_customer_order_details()`

* Parses OrderIDs from preferred/retail order CSVs
* Visits `/orderdetails` pages
* Extracts:

  * Product names
  * Prices
  * Customer type
* Skips already-scraped orders

### `generate_profiles()`

* Combines customer reports, orders, and product-level data
* Adds segmentation (`Active`, `Dormant`, `New`) and buyer type
* Saves final output in `/data/historical_data/customer_profiles_<MM_YYYY>.csv`

---

## 📦 Example Usage

```bash
uv run -m scraper.scraper_pipeline
```

This will:

1. Load env vars
2. Run headless browser
3. Scrape:

   * Customers, new customers, PCS tracker
   * Preferred/Retail orders
   * Order detail pages
4. Output logs + CSVs to `/data`

---

## 💡 Highlights

* ✅ **Stealth-enabled scraping** with random viewports, delays, and user agents
* ⏱ **Idempotent**: skips customers/orders already scraped
* ⭮ **Human-like behavior**: mimics realistic typing, page waits
* 📊 **Monthly-tracked CSVs**: all outputs versioned by `MM_YYYY`
* 🧠 **Customer segmentation** ready for marketing pipelines

---

## 📁 Output Files (in `/data/`)

| File                                            | Description                       |
| ----------------------------------------------- | --------------------------------- |
| `advocare_customers_MM_YYYY.csv`                | Main customer report              |
| `advocare_new_customers_MM_YYYY.csv`            | New customers                     |
| `advocare_pcs_tracker_MM_YYYY.csv`              | Discount progress tracker         |
| `advocare_preferred_orders_MM_YYYY.csv`         | Preferred customer orders         |
| `advocare_retail_orders_MM_YYYY.csv`            | Retail customer orders            |
| `order_details_MM_YYYY.csv`                     | Detailed order-level product data |
| `historical_data/customer_profiles_MM_YYYY.csv` | Final enriched customer profiles  |

---

## 🧪 Debug Mode

To limit scraping to a few entries for testing, set in `.env`:

```env
SCRAPER_DEBUG=true
SCRAPER_DEBUG_LIMIT=5
```

---

## 🚜 Back to Dashboard

Return to [AdvoCare Dashboard Main README](../../README.md)

---
