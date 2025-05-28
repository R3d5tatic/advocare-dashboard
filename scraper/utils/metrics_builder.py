
import os
import pandas as pd
from pathlib import Path

def to_first_last(name: str):
    parts = name.upper().strip().split(", ")
    return f"{parts[1]} {parts[0]}" if len(parts) == 2 else name.upper().strip()

def normalize(series):
    return series.astype(str).str.upper().str.strip()

def classify_segment(row, order_ids):
    if pd.isna(row["total_orders"]) or row["total_orders"] == 0:
        return "New"
    elif row.get("last_order_id") and row["last_order_id"] in order_ids:
        return "Active"
    else:
        return "Dormant"

def get_buyer_type(row):
    if pd.isna(row["total_orders"]):
        return "No Orders"
    elif row["total_orders"] == 1:
        return "One-Time Buyer"
    else:
        return "Repeat Buyer"

def build_customer_profiles(
    customers_file,
    new_customers_file,
    preferred_orders_file,
    retail_orders_file,
    order_details_file,
    discount_file,
    month_str,
    output_dir="data/metrics/historical_data"
):
    print("🛠️ Building customer tracker...")

    # === File Paths ===
    os.makedirs(output_dir, exist_ok=True)
    output_file = os.path.join(output_dir, f"customer_profiles_{month_str}.csv")

    # === Load Inputs ===
    customers_df = pd.read_csv(customers_file)
    discount_df = pd.read_csv(discount_file)
    preferred_df = pd.read_csv(preferred_orders_file)
    retail_df = pd.read_csv(retail_orders_file)
    order_details_df = pd.read_csv(order_details_file)

    # 🔒 Safe load for new_customers_file
    new_customers_df = pd.DataFrame()
    if new_customers_file and Path(new_customers_file).exists():
        try:
            new_customers_df = pd.read_csv(new_customers_file)
            if new_customers_df.empty:
                print("⚠️ New Customers CSV is empty — skipping enrichment.")
        except Exception as e:
            print(f"⚠️ Failed to read new_customers_file: {e}")
    else:
        print("⚠️ New Customers file missing — skipping enrichment.")

    # === Normalize & Merge ===
    customers_df["fullName_upper"] = customers_df["fullName"].apply(to_first_last)
    customers_df["distributorNumber"] = customers_df["distributorNumber"].astype(str).str.strip()
    discount_df["customerNumber"] = discount_df["customerNumber"].astype(str).str.strip()

    discount_cols = [
        "customerNumber",
        "amountToNextDiscountLevel",
        "currentPurchasePeriodVolume",
        "nextDiscountLevel",
    ]
    if "status.value" in discount_df.columns:
        discount_cols.append("status.value")
    elif "status_value" in discount_df.columns:
        discount_df.rename(columns={"status_value": "status.value"}, inplace=True)
        discount_cols.append("status.value")

    customers_df = customers_df.merge(
        discount_df[discount_cols],
        left_on="distributorNumber",
        right_on="customerNumber",
        how="left"
    )

    # === Orders Normalization ===
    order_details_df = order_details_df[order_details_df["productName"].notna()]
    order_details_df["orderID"] = order_details_df["orderID"].astype(str).str.strip()
    preferred_df["Customer Name_upper"] = normalize(preferred_df["Customer Name"])
    retail_df["Customer Name_upper"] = normalize(retail_df["Customer Name"])
    preferred_df["Order Number"] = preferred_df["Order Number"].astype(str).str.strip()
    retail_df["Order Number"] = retail_df["Order Number"].astype(str).str.strip()

    all_orders = pd.concat([
        preferred_df[["Order Number", "Customer Name_upper"]],
        retail_df[["Order Number", "Customer Name_upper"]]
    ])
    order_to_name = dict(zip(all_orders["Order Number"], all_orders["Customer Name_upper"]))
    order_details_df["fullName_upper"] = order_details_df["orderID"].map(order_to_name)
    merged_orders = order_details_df[order_details_df["fullName_upper"].notna()]

    # === Summary Metrics ===
    customer_type_map = (
        merged_orders.groupby("fullName_upper")["customerType"]
        .agg(lambda x: x.mode()[0] if not x.mode().empty else "Unknown")
        .reset_index()
    )

    summary_df = (
        merged_orders.groupby("fullName_upper")
        .agg(
            total_orders=("orderID", "nunique"),
            top_product=("productName", lambda x: x.mode()[0] if not x.mode().empty else "N/A"),
            last_order_id=("orderID", "last")
        )
        .reset_index()
    )

    profile_df = customers_df.merge(summary_df, on="fullName_upper", how="left")
    profile_df = profile_df.merge(customer_type_map, on="fullName_upper", how="left")

    profile_df["segment"] = profile_df.apply(lambda row: classify_segment(row, merged_orders["orderID"].tolist()), axis=1)
    profile_df["buyer_type"] = profile_df.apply(get_buyer_type, axis=1)

    # === First Seen Month Logic (Safe) ===
    if not new_customers_df.empty and "emailAddress" in new_customers_df.columns:
        new_customers_df["emailAddress"] = new_customers_df["emailAddress"].astype(str).str.lower().str.strip()
        first_seen_map = new_customers_df.groupby("emailAddress")["Month"].min().to_dict()
        profile_df["first_seen_month"] = profile_df["emailAddress"].astype(str).str.lower().str.strip().map(first_seen_map)
        profile_df["guest_to_pc"] = profile_df.apply(
            lambda row: "Yes" if row["first_seen_month"] and "guest" in str(row.get("customerType", "")).lower() and "PC@" in str(row.get("status.value", "")) else "No",
            axis=1
        )
    else:
        profile_df["first_seen_month"] = None
        profile_df["guest_to_pc"] = "No"

    if "status.value" not in profile_df.columns:
        profile_df["status.value"] = None

    customer_profiles = profile_df[[
        "fullName", "emailAddress", "first_seen_month", "guest_to_pc", "customerType",
        "status.value", "total_orders", "top_product", "segment", "buyer_type",
        "amountToNextDiscountLevel", "currentPurchasePeriodVolume", "nextDiscountLevel"
    ]]
    customer_profiles.to_csv(output_file, index=False)
    print(f"✅ Saved customer profile CSV to: {output_file}")

    return profile_df

def update_persistent_tracker(profile_df, month_str, tracker_path="data/metrics/persistent_tracker.csv"):
    tracker_snapshot = profile_df[[
        "emailAddress", "first_seen_month", "segment", "buyer_type",
        "amountToNextDiscountLevel", "currentPurchasePeriodVolume", "nextDiscountLevel"
    ]].copy()
    tracker_snapshot["Month"] = month_str

    if os.path.exists(tracker_path):
        existing = pd.read_csv(tracker_path)
        last_seen = (
            existing[existing["Month"] != month_str]
            .sort_values("Month")
            .drop_duplicates("emailAddress", keep="last")[["emailAddress", "segment"]]
        )
        tracker_snapshot = tracker_snapshot.merge(
            last_seen, on="emailAddress", how="left", suffixes=("", "_prev")
        )
        tracker_snapshot["segment_change"] = tracker_snapshot.apply(
            lambda row: f"{row['segment_prev']} → {row['segment']}"
            if pd.notna(row["segment_prev"]) and row["segment_prev"] != row["segment"]
            else "No Change",
            axis=1,
        )
        updated_log = pd.concat([existing, tracker_snapshot], ignore_index=True)
    else:
        tracker_snapshot["segment_prev"] = None
        tracker_snapshot["segment_change"] = "N/A"
        updated_log = tracker_snapshot

    updated_log.to_csv(tracker_path, index=False)
    print(f"✅ Persistent tracker updated: {tracker_path}")
