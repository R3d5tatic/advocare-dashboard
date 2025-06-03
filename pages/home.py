import streamlit as st
import json
import pandas as pd

from datetime import datetime
from utils.path_manager import path_manager

st.title("📊 AdvoCare Dashboard Overview")

# === Load customer_info.json
customer_info_path = path_manager.get_path("data", "customer_info.json")
if customer_info_path.exists():
    with open(customer_info_path, "r") as f:
        data = json.load(f)

    customers = data["customers"]

    # === Compute Core Metrics
    total_customers = len(customers)
    total_orders = sum(c.get("total_orders", 0) or 0 for c in customers)
    avg_orders = round(total_orders / total_customers, 2) if total_customers else 0

    last_order_dates = [
        datetime.strptime(c["lastOrderDate"], "%Y-%m-%d")
        for c in customers if c.get("lastOrderDate")
    ]
    most_recent_order = max(last_order_dates).strftime("%B %d, %Y") if last_order_dates else "N/A"

    # === Display Core Metrics
    st.subheader("📈 Key Metrics")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Customers", total_customers)
    col2.metric("Total Orders", total_orders)
    col3.metric("Avg Orders / Customer", avg_orders)
    col4.metric("Most Recent Order", most_recent_order)

    # === Segmentation Logic
    now = datetime.now()
    segments = {
        "New": [],
        "Active": [],
        "Dormant": [],
        "Follow-Up": [],
        "No Orders": []
    }

    for c in customers:
        # Normalize
        orders = c.get("total_orders", 0) or 0
        follow_up = c.get("follow_up_sequence", {})
        segment = c.get("segment", "").lower()
        last_order = c.get("lastOrderDate")

        # New
        if segment == "new":
            segments["New"].append(c)

        # No orders
        if orders == 0:
            segments["No Orders"].append(c)

        # Follow-up
        if follow_up:
            segments["Follow-Up"].append(c)

        # Active/Dormant logic
        if last_order:
            try:
                last_dt = datetime.strptime(last_order, "%Y-%m-%d")
                days_since = (now - last_dt).days
                if days_since > 90:
                    segments["Dormant"].append(c)
                else:
                    if segment != "new":
                        segments["Active"].append(c)
            except:
                segments["Dormant"].append(c)  # fallback
        else:
            segments["Dormant"].append(c)

    # === Display Segmentation Metrics
    st.subheader("🧮 Segmentation Summary")
    cols = st.columns(5)
    cols[0].metric("🆕 New", len(segments["New"]))
    cols[1].metric("🟢 Active", len(segments["Active"]))
    cols[2].metric("🟡 Dormant", len(segments["Dormant"]))
    cols[3].metric("📧 Follow-Up", len(segments["Follow-Up"]))
    cols[4].metric("❌ No Orders", len(segments["No Orders"]))

    # === Interactive Tables Per Segment
    st.subheader("👥 View Customers by Segment")
    for seg in ["New", "Active", "Dormant", "Follow-Up", "No Orders"]:
        with st.expander(f"{seg} Customers ({len(segments[seg])})", expanded=False):
            df = pd.DataFrame(segments[seg])
            if not df.empty:
                st.dataframe(df[["fullName", "email", "total_orders", "top_product", "lastOrderDate"]])
                csv = df.to_csv(index=False).encode("utf-8")
                st.download_button(
                    label=f"📥 Download {seg} CSV",
                    data=csv,
                    file_name=f"{seg.lower()}_customers.csv",
                    mime="text/csv",
                    use_container_width=True
                )
            else:
                st.info("No customers in this segment.")

else:
    st.error("❌ customer_info.json not found.")
