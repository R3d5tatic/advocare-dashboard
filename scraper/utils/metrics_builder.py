
import os
import pandas as pd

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

def build_customer_tracker(
    customers_file,
    preferred_orders_file,
    retail_orders_file,
    order_details_file,
    discount_file,
    new_customers_file,
    month_str,
    output_file="data/metrics/customer_tracker.xlsx"
):
    print("🛠️ Building customer tracker...")

    customers_df = pd.read_csv(customers_file)
    discount_df = pd.read_csv(discount_file)
    new_customers_df = pd.read_csv(new_customers_file)
    order_details_df = pd.read_csv(order_details_file)
    preferred_df = pd.read_csv(preferred_orders_file)
    retail_df = pd.read_csv(retail_orders_file)

    customers_df["fullName_upper"] = customers_df["fullName"].apply(to_first_last)
    customers_df["distributorNumber"] = customers_df["distributorNumber"].astype(str).str.strip()
    discount_df["customerNumber"] = discount_df["customerNumber"].astype(str).str.strip()

    print(f"🔍 customers_df rows before merge: {len(customers_df)}")
    print(f"🔍 discount_df unique customerNumbers: {discount_df['customerNumber'].nunique()}")
    print("🧩 discount_df columns:", discount_df.columns.tolist())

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
    else:
        print("⚠️ 'status.value' not found in discount_df. Skipping enrichment.")

    customers_df = customers_df.merge(
        discount_df[discount_cols],
        left_on="distributorNumber",
        right_on="customerNumber",
        how="left"
    )

    print(customers_df)

    enriched_count = customers_df.get("status.value", pd.Series()).notna().sum()
    print(f"✅ Customers enriched with status.value: {enriched_count}")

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

    new_customers_df["emailAddress"] = new_customers_df["emailAddress"].astype(str).str.lower().str.strip()
    first_seen_map = new_customers_df.groupby("emailAddress")["Month"].min().to_dict()
    profile_df["first_seen_month"] = profile_df["emailAddress"].astype(str).str.lower().str.strip().map(first_seen_map)
    profile_df["guest_to_pc"] = profile_df.apply(
        lambda row: "Yes" if row["first_seen_month"] and "guest" in str(row.get("customerType", "")).lower() and "PC@" in str(row.get("status.value", "")) else "No",
        axis=1
    )

    if "status.value" not in profile_df.columns:
        profile_df["status.value"] = None

    customer_profiles = profile_df[[
        "fullName", "emailAddress", "first_seen_month", "guest_to_pc", "customerType",
        "status.value", "total_orders", "top_product", "segment", "buyer_type",
        "amountToNextDiscountLevel", "currentPurchasePeriodVolume", "nextDiscountLevel"
    ]]

    progression_snapshot = profile_df[[
        "emailAddress", "first_seen_month", "segment", "buyer_type",
        "amountToNextDiscountLevel", "currentPurchasePeriodVolume", "nextDiscountLevel"
    ]].copy()
    progression_snapshot["Month"] = month_str

    if os.path.exists(output_file):
        try:
            existing = pd.read_excel(output_file, sheet_name="historical_progression_log")
            merged_log = pd.concat([existing, progression_snapshot], ignore_index=True)
        except Exception:
            merged_log = progression_snapshot
    else:
        merged_log = progression_snapshot

    try:
        last_seen = merged_log[merged_log["Month"] != month_str].sort_values("Month").drop_duplicates("emailAddress", keep="last")[["emailAddress", "segment"]]
        progression_snapshot = progression_snapshot.merge(last_seen, on="emailAddress", how="left", suffixes=("", "_prev"))
        progression_snapshot["segment_change"] = progression_snapshot.apply(
            lambda row: f"{row['segment_prev']} → {row['segment']}" if pd.notna(row["segment_prev"]) and row["segment_prev"] != row["segment"] else "No Change",
            axis=1
        )
    except Exception:
        progression_snapshot["segment_change"] = "N/A"

    with pd.ExcelWriter(output_file, engine="openpyxl", mode="a" if os.path.exists(output_file) else "w") as writer:
        customer_profiles.to_excel(writer, sheet_name=f"profile_{month_str}", index=False)
        progression_snapshot.to_excel(writer, sheet_name=f"tracker_{month_str}", index=False)
        merged_log.to_excel(writer, sheet_name="historical_progression_log", index=False)

    print(f"✅ Tracker written to {output_file}")
