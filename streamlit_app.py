import streamlit as st
from curl_cffi import requests
from bs4 import BeautifulSoup
import sqlite3
import json
import re


# ---------------- DATABASE ----------------
def init_db():
    conn = sqlite3.connect("products.db")
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_title TEXT,
        price INTEGER,
        product_url TEXT UNIQUE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()


def save_product(product):
    conn = sqlite3.connect("products.db")
    cursor = conn.cursor()

    cursor.execute("""
    INSERT OR IGNORE INTO products (product_title, price, product_url)
    VALUES (?, ?, ?)
    """, (
        product["product_title"],
        product["price"],
        product["product_url"]
    ))

    conn.commit()
    conn.close()


def get_all_products():
    conn = sqlite3.connect("products.db")
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM products")
    rows = cursor.fetchall()

    conn.close()
    return rows


# ---------------- SCRAPER ----------------
def fetch_flipkart_price(product_url: str):
    try:
        response = requests.get(
            product_url,
            impersonate="chrome110",
            timeout=30
        )
    except Exception as e:
        return {"success": False, "message": str(e)}

    if response.status_code != 200:
        return {"success": False, "message": f"Request failed: status_code={response.status_code}"}

    html = response.text
    soup = BeautifulSoup(html, "html.parser")

    title = None
    if soup.title:
        title = soup.title.text.split("|")[0].strip()

    match = re.search(r'window\.__INITIAL_STATE__\s*=\s*(\{.*?\});', html)

    if not match:
        return {"success": False, "message": "Product data not found"}

    try:
        data = json.loads(match.group(1))
    except Exception as e:
        return {"success": False, "message": f"Failed to parse product data: {e}"}

    def find_price(obj):
        if isinstance(obj, dict):
            if "finalPrice" in obj and obj["finalPrice"] is not None:
                return obj["finalPrice"]
            for v in obj.values():
                result = find_price(v)
                if result:
                    return result
        elif isinstance(obj, list):
            for item in obj:
                result = find_price(item)
                if result:
                    return result
        return None

    price = find_price(data)

    if not price:
        return {"success": False, "message": "Price not found"}

    return {
        "success": True,
        "product_title": title or "(Untitled)",
        "price": price,
        "product_url": product_url
    }


# ---------------- UI ----------------
st.set_page_config(page_title="Flipkart Price Tracker", layout="centered")

st.title("🛒 Flipkart Product Price Tracker")

init_db()

url = st.text_input("Enter Flipkart Product URL")

if st.button("Fetch Product"):
    if not url:
        st.warning("Please enter a product URL")
    else:
        with st.spinner("Fetching product..."):
            result = fetch_flipkart_price(url)

        if result["success"]:
            st.success("Product fetched successfully")

            st.write("### Product Details")
            st.write("**Title:**", result["product_title"])
            st.write("**Price:**", result["price"])

            save_product(result)
            st.success("Saved to database")

        else:
            st.error(result["message"])


# ---------------- SHOW DATABASE ----------------
st.write("## Stored Products")

products = get_all_products()

if products:
    for p in products:
        st.write({
            "ID": p[0],
            "Title": p[1],
            "Price": p[2],
            "URL": p[3],
            "Created": p[4]
        })
else:
    st.info("No products saved yet.")
