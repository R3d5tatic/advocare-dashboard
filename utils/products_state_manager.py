# utils/products_state_manager.py
import json
from pathlib import Path
from typing import List, Dict
import uuid

PRODUCTS_PATH = Path("data/products.json")
PRODUCTS_PATH.parent.mkdir(parents=True, exist_ok=True)

def load_products() -> List[Dict]:
    if PRODUCTS_PATH.exists():
        return json.load(open(PRODUCTS_PATH, "r", encoding="utf-8"))
    return []

def save_products(products: List[Dict]) -> None:
    with open(PRODUCTS_PATH, "w", encoding="utf-8") as f:
        json.dump(products, f, indent=2)

def add_product(name: str, description: str, price: float, benefits: List[str]) -> bool:
    name_clean = name.strip()
    products = load_products()
    if not name_clean or any(p["name"] == name_clean for p in products):
        return False

    new_product = {
        "id": name_clean.lower().replace(" ", "_").replace("\u00ae", "") + "_" + uuid.uuid4().hex[:6],
        "name": name_clean,
        "description": description.strip(),
        "price": float(price),
        "benefits": [b.strip() for b in benefits if b.strip()]
    }
    products.append(new_product)
    save_products(products)
    return True

def update_product_by_id(product_id: str, updated: Dict) -> bool:
    products = load_products()
    for p in products:
        if p["id"] == product_id:
            p.update({
                "name": updated["name"].strip(),
                "description": updated["description"].strip(),
                "price": float(updated["price"]),
                "benefits": [b.strip() for b in updated["benefits"] if b.strip()]
            })
            save_products(products)
            return True
    return False

def delete_product_by_id(product_id: str) -> bool:
    products = load_products()
    new_products = [p for p in products if p["id"] != product_id]
    if len(new_products) < len(products):
        save_products(new_products)
        return True
    return False
