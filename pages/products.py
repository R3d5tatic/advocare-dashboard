import streamlit as st
from utils import products_state_manager as psm

st.title("🥤 Manage Advocare Products")

# === Load current products ===
products = psm.load_products()

# === Add Product UI ===
with st.expander("➕ Add New Product"):
    new_name = st.text_input("Product Name")
    new_description = st.text_area("Short Description")
    new_price = st.number_input("Price (USD)", min_value=0.00, step=0.01, value=49.95)
    new_benefits = st.text_area("Benefits (comma-separated)", placeholder="Supports energy, Low calories, ...")

    if st.button("Add Product"):
        success = psm.add_product(
            name=new_name,
            description=new_description,
            price=new_price,
            benefits=new_benefits.split(",")
        )
        if success:
            st.success(f"✅ Product '{new_name}' added.")
            st.experimental_rerun()
        else:
            st.warning("⚠️ Product already exists or name is empty.")

# === Existing Products List ===
st.divider()
st.subheader("📦 Existing Products")

for product in products:
    product_id = product["id"]
    with st.expander(f"{product['name']} (${product['price']})"):
        name = st.text_input("Name", value=product["name"], key=f"name_{product_id}")
        description = st.text_area("Description", value=product["description"], key=f"desc_{product_id}")
        price = st.number_input("Price", value=product["price"], key=f"price_{product_id}")
        benefits_raw = st.text_area("Benefits", value=", ".join(product["benefits"]), key=f"benefits_{product_id}")
        benefits = [b.strip() for b in benefits_raw.split(",") if b.strip()]

        if st.button("💾 Save Changes", key=f"save_{product_id}"):
            updated = {
                "name": name,
                "description": description,
                "price": price,
                "benefits": benefits
            }
            psm.update_product_by_id(product_id, updated)
            st.success("✅ Changes saved.")
            st.experimental_rerun()

        if st.button("🗑️ Delete Product", key=f"delete_{product_id}"):
            psm.delete_product_by_id(product_id)
            st.warning("🗑️ Product deleted.")
            st.experimental_rerun()
