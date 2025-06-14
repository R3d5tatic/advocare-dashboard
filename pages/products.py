import streamlit as st
from utils import products_state_manager as psm

st.title("🥤 Manage AdvoCare Products")

# === Load current products ===
products = psm.load_products()

# === Add Product UI ===
with st.expander("➕ Add New Product"):
    new_name = st.text_input(
        "Product Name", 
        help="Enter a unique name for the new product (e.g., Spark Energy)"
    )
    new_description = st.text_area(
        "Short Description", 
        help="Briefly describe what this product is or what it's used for."
    )
    new_price = st.number_input(
        "Price (USD)", 
        min_value=0.00, step=0.01, value=49.95,
        help="Set the retail price for this product in U.S. dollars."
    )
    new_benefits = st.text_area(
        "Benefits (comma-separated)", 
        placeholder="Supports energy, Low calories, ...",
        help="List key product benefits separated by commas (e.g., Energy boost, Sugar-free)"
    )

    if st.button("Add Product", help="Click to save the new product"):
        success = psm.add_product(
            name=new_name,
            description=new_description,
            price=new_price,
            benefits=new_benefits.split(",")
        )
        if success:
            st.success(f"✅ Product '{new_name}' added.")
            st.rerun()
        else:
            st.warning("⚠️ Product already exists or name is empty.")

# === Existing Products List ===
st.divider()
st.subheader("📦 Existing Products")

for product in products:
    product_id = product["id"]
    with st.expander(f"{product['name']} (${product['price']})"):
        name = st.text_input(
            "Name", 
            value=product["name"], 
            key=f"name_{product_id}",
            help="Edit the product name."
        )
        description = st.text_area(
            "Description", 
            value=product["description"], 
            key=f"desc_{product_id}",
            help="Edit the product description."
        )
        price = st.number_input(
            "Price", 
            value=product["price"], 
            key=f"price_{product_id}",
            help="Edit the product price."
        )
        benefits_raw = st.text_area(
            "Benefits", 
            value=", ".join(product["benefits"]), 
            key=f"benefits_{product_id}",
            help="Edit benefits (comma-separated)."
        )
        benefits = [b.strip() for b in benefits_raw.split(",") if b.strip()]

        if st.button("💾 Save Changes", key=f"save_{product_id}", help="Save any edits to this product"):
            updated = {
                "name": name,
                "description": description,
                "price": price,
                "benefits": benefits
            }
            psm.update_product_by_id(product_id, updated)
            st.success("✅ Changes saved.")
            st.rerun()

        if st.button("🗑️ Delete Product", key=f"delete_{product_id}", help="Permanently delete this product"):
            psm.delete_product_by_id(product_id)
            st.warning("🗑️ Product deleted.")
            st.rerun()
